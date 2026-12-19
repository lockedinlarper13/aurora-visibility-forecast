"""Read back the two independent AUR-052 runs and verify saved products."""
import csv
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

import integration as i

LEADS = (30, 60, 90, 120, 180)
PRODUCTS = ('availability.fixture.json', 'counts.fixture.csv', 'evaluation.fixture.json',
            'model_audit.fixture.json', 'model_checks.fixture.json', 'reliability.fixture.svg',
            'runtime.fixture.json')
NOTEBOOK = 'AUR-052.executed.ipynb'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(a, b):
    for run in (a, b):
        i.need({p.name for p in (run / 'fixture_run').iterdir()} == set(PRODUCTS),
               'unexpected output membership')
    for name in (NOTEBOOK, *(f'fixture_run/{n}' for n in PRODUCTS)):
        left = digest(a / name)
        i.need(left == digest(b / name), f'replay digest mismatch: {name}')
        print(left, name)
    original = read(a / 'AUR-052.fixture.ipynb')
    executed = read(a / NOTEBOOK)
    printed = ''
    count = 0
    for cell in executed['cells']:
        if cell['cell_type'] == 'code':
            count += 1
            i.need(cell['execution_count'] == count and len(cell['outputs']) == 1 and
                   cell['outputs'][0]['name'] == 'stdout', 'missing or unexpected notebook output')
            printed += ''.join(cell['outputs'][0]['text'])
            cell.update(execution_count=None, outputs=[])
    i.need(count == 4 and executed == original, 'executed notebook does not match its source')
    out = a / 'fixture_run'
    model, check_model, _ = i.load_components()
    raw = read(out / 'model_audit.fixture.json')
    audits = read(out / 'model_checks.fixture.json')
    i.need(check_model.verify(raw) == audits, 'saved model audit mismatch')
    cohort = model.fixture()
    outcomes = dict(zip(cohort.ids, cohort.y, strict=True))
    reports = read(out / 'evaluation.fixture.json')
    i.need(set(reports) == {'primary', 'forward'}, 'wrong evaluation sections')
    with (out / 'counts.fixture.csv').open(newline='', encoding='utf-8') as stream:
        lines = list(csv.DictReader(stream))
    table = {(line['split'], int(line['lead_min'])): line for line in lines}
    i.need(len(lines) == len(table) == 10, 'wrong count table size')
    svg = ElementTree.parse(out / 'reliability.fixture.svg').getroot()
    ns = {'s': 'http://www.w3.org/2000/svg'}
    i.need('SYNTHETIC FIXTURE ONLY' in (svg.findtext('s:title', '', ns) or ''), 'unlabeled figure')
    dots = iter(svg.findall('s:circle', ns))
    for scope, n in [('primary', 720), ('forward', 192)]:
        deltas, block_sets = [], []
        for j, lead in enumerate(LEADS):
            rows = [r for run in raw['runs'] if run['lead'] == lead and
                    (run['split'] == 'forward') == (scope == 'forward') for r in run['predictions']]
            ids = Counter(r['fixture_id'] for r in rows)
            i.need(len(ids) == n and set(ids.values()) == {1}, 'missing or duplicate artifact rows')
            block_sets.append({r['event_block'] for r in rows})
            entry = reports[scope]['by_lead'][str(lead)]
            squared = lambda row, p: (row['p_' + p] - int(outcomes[row['fixture_id']])) ** 2
            for p in ('history', 'latest'):
                score = math.fsum(squared(r, p) for r in rows) / n
                i.need(math.isclose(score, entry['brier'][p], abs_tol=1e-14), 'saved Brier mismatch')
                ordered = sorted(rows, key=lambda r: (r['p_' + p], r['fixture_id']))
                pos = 0
                for reliability in entry['reliability'][p]:
                    k = reliability['n']
                    bucket = ordered[pos:pos+k]
                    pos += k
                    mean = math.fsum(r['p_' + p] for r in bucket) / k
                    rate = sum(int(outcomes[r['fixture_id']]) for r in bucket) / k
                    i.need(reliability['denominator'] == n and math.isclose(mean, reliability['mean_probability'])
                           and rate == reliability['observed_rate'], 'saved reliability bin mismatch')
                    if scope == 'primary':
                        dot = next(dots)
                        x, y = 25 + 225 * (j % 3), 85 + 165 * (j // 3)
                        i.need(dot.attrib['cx'] == f'{x + 116 * mean:.3f}' and
                               dot.attrib['cy'] == f'{y + 116 * (1 - rate):.3f}', 'SVG point mismatch')
                i.need(pos == n and len(entry['reliability'][p]) == 10, 'wrong reliability coverage')
            delta = math.fsum(squared(r, 'history') - squared(r, 'latest') for r in rows) / n
            i.need(math.isclose(delta, entry['brier']['delta'], abs_tol=1e-14), 'saved paired delta mismatch')
            deltas.append(delta)
            g = sum(r['p_geomagnetic'] is not None for r in rows)
            line = table[scope, lead]
            i.need(line['scope'] == 'synthetic_only' and int(line['geomagnetic_matched']) == g and
                   entry['baseline_skill']['geomagnetic']['n'] == g, 'geomagnetic denominator mismatch')
            for stage in ('planned', 'issued', 'verified', 'scored'):
                i.need(int(line[stage]) == entry['counts'][stage]['n'] ==
                       entry['counts'][stage]['denominator'] == n, 'count table mismatch')
        primary = reports[scope]['primary']
        i.need(math.isclose(primary['estimate'], math.fsum(deltas) / len(LEADS), abs_tol=1e-14),
               'saved equal-lead estimate mismatch')
        i.need(all(k == block_sets[0] for k in block_sets), 'inconsistent blocks across leads')
        i.need(primary['bootstrap'] == dict(blocks=len(block_sets[0]), seed=20261206,
               attempted=10000, valid=10000, invalid=0), 'bootstrap bookkeeping mismatch')
        print(f'{scope}: verified {n} rows/lead over {len(block_sets[0])} blocks, delta {primary["estimate"]}')
    i.need(next(dots, None) is None, 'unexpected extra SVG points')
    i.need((out / 'counts.fixture.csv').read_text() in printed, 'notebook omitted saved counts')
    print('PASS: notebook, 7 products, two byte-identical runs, and independent saved-output checks')


if __name__ == '__main__':
    verify(Path('replay/first'), Path('replay/second'))
