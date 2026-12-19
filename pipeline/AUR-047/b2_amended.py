"""AUR-047 B2 only: Claude mailbox 2026-12-07T23:40Z, runbook §4 B2/A.1/A.3."""
import csv
import hashlib
import io
import json
import math
import random
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pyarrow as pa
from pyarrow import csv as arrow

ROOT = Path('/Users/leo/Aurora_Data_v3')
DEST = Path(__file__).resolve().parent
MANIFEST = 'manifests/manifest.csv'
CLEAN = 'raw/aurorasaurus/web_observations_2014-08-01_to_2025-08-02_cleaned.csv'
TRANS = 'raw/aurorasaurus/web_observation_2014-08-01_to_2025-08-02_transformed.csv'
PINS = {CLEAN: 'a411123264b2b5d364047cc47f417cc9310c9525d8866e6d03dbb69c5e636c21',
        TRANS: 'ef3df3cafc43e41c96b73750a4875595bd869b14aca91361ea6fe4a8a8fbc6ca'}
CLEAN_FIELDS = ('obs_id', 'time_start', 'st_y', 'st_x')
KEY_FIELDS = ('address_state', 'height_id', 'address_country', 'colors', 'sky_id', 'activities_id', 'types', 'on_going')
TRANS_FIELDS = CLEAN_FIELDS + ('time_end', 'timestamp', 'raw_row_num') + KEY_FIELDS
PRIMARY = datetime(2021, 1, 1, tzinfo=UTC)
STOP = datetime(2025, 8, 3, tzinfo=UTC)
LEADS = (30, 60, 90, 120, 180)
SEED = 20261206


def options(fields, allowed):
    if not fields or len(fields) != len(set(fields)) or not set(fields) <= set(allowed):
        raise ValueError('projection rejected before input open')
    return arrow.ConvertOptions(include_columns=list(fields), column_types={k: pa.string() for k in fields})


def projected_fixture(data, fields):
    return arrow.read_csv(pa.BufferReader(data), convert_options=options(fields, TRANS_FIELDS)).to_pylist()


def projected(path, fields):
    by_path = {ROOT / CLEAN: CLEAN_FIELDS, ROOT / TRANS: TRANS_FIELDS}
    if path not in by_path or path.resolve() != path:
        raise ValueError('input path not allowlisted')
    convert = options(fields, by_path[path])
    with (ROOT / MANIFEST).open(newline='') as f:
        matches = [r['sha256'] for r in csv.DictReader(f) if r['path'] == str(path.relative_to(ROOT))]
    if matches != [PINS[str(path.relative_to(ROOT))]]:
        raise ValueError('snapshot manifest pin mismatch')
    # Read opaque bytes for integrity only; Arrow materializes only the explicit projection.
    with path.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != matches[0]:
            raise ValueError('export digest mismatch')
        f.seek(0)
        table = arrow.read_csv(f, convert_options=convert)
    if table.column_names != list(fields):
        raise ValueError('materialized schema differs from projection')
    print(f'INPUT verified {path} {matches[0]} columns={table.column_names}', file=sys.stderr)
    return table.to_pylist()


def utc(value):
    t = datetime.fromisoformat(value)
    return t.astimezone(UTC) if t.tzinfo else t.replace(tzinfo=UTC)


def observed(row):
    t = utc(row['time_start'])
    if t >= STOP:
        raise ValueError('observation period outside pinned development export')
    return t


def geometry(row, t):
    lat, lon = float(row['st_y']), float(row['st_x'])
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise ValueError('non-finite coordinates')
    if abs(lat) >= 89.9:
        return None
    return (t.replace(minute=(t.minute//30)*30, second=0, microsecond=0), math.floor(lat), math.floor(lon))


def analyze(clean, transformed):
    cleaned_ids = {r['obs_id'] for r in clean}
    yearly = defaultdict(lambda: {'cleaned_reports': 0, 'added_reports': 0, 'sensitivity_removed': 0})
    all_cells, sensitivity_cells = set(), set()
    collisions = defaultdict(list)
    added_before_geometry = 0
    for r in clean:
        t = observed(r)
        cell = geometry(r, t)
        if cell is not None:
            yearly[t.year]['cleaned_reports'] += 1
            all_cells.add(cell)
            sensitivity_cells.add(cell)
    for r in transformed:
        t = observed(r)
        if r['obs_id'] in cleaned_ids or r['sky_id'] not in {'clou', 'brig'} or not r['time_end']:
            continue
        end = utc(r['time_end'])
        duration = end - t
        if duration >= timedelta(hours=12):
            continue
        added_before_geometry += 1
        cell = geometry(r, t)
        if cell is None:
            continue
        yearly[t.year]['added_reports'] += 1
        all_cells.add(cell)
        key = (t, end, duration, *(r[f] for f in KEY_FIELDS), cell)
        collisions[key].append(r)

    kept = set()
    groups = Counter()
    for key, members in collisions.items():
        t, cell = key[0], key[-1]
        if len(members) > 1:
            groups[t.year] += 1
            yearly[t.year]['sensitivity_removed'] += len(members) - 1
            rank = [(utc(r['timestamp']), int(r['raw_row_num'])) for r in members]
            if len(rank) != len(set(rank)):
                raise ValueError('unresolved timestamp/raw_row_num tie')
            winner = min(rank)[1]
        else:
            winner = int(members[0]['raw_row_num'])
        if winner in kept:
            raise ValueError('winning raw_row_num not unique')
        kept.add(winner)
        sensitivity_cells.add(cell)
    if sensitivity_cells != all_cells:
        raise ValueError('sensitivity changed cell-window membership')

    all_counts = Counter(cell[0] for cell in all_cells)
    window_counts = {w: n for w, n in all_counts.items() if w >= PRIMARY}
    blocks = []
    for w in sorted(window_counts):
        if not blocks or w - blocks[-1][-1] >= timedelta(hours=24):
            blocks.append([])
        blocks[-1].append(w)
    rows = [sum(window_counts[w] for w in b) * len(LEADS) for b in blocks]
    sequence = list(range(len(blocks)))
    random.Random(SEED).shuffle(sequence)
    sequence.sort(key=lambda i: -rows[i])  # seeded ties, largest block first
    folds = [{'fold': f, 'rows': 0, 'windows': 0, 'cell_windows': 0, 'blocks': 0} for f in range(1, 6)]
    assignments = {}
    for i in sequence:
        d = min(folds, key=lambda f: (f['rows'], f['fold']))
        d['rows'] += rows[i]
        d['blocks'] += 1
        d['windows'] += len(blocks[i])
        d['cell_windows'] += rows[i]//len(LEADS)
        assignments[i] = d['fold']
    ledger = [{'window': w.isoformat(), 'block': i+1, 'fold': assignments[i], 'cell_windows': window_counts[w]}
              for i, block in enumerate(blocks) for w in block]
    detail = [{'block': i+1, 'first': b[0].isoformat(), 'last': b[-1].isoformat(), 'fold': assignments[i],
               'rows': rows[i], 'windows': len(b)} for i, b in enumerate(blocks)]
    p_years = [y for y in yearly if y >= PRIMARY.year]
    for y in yearly:
        d = yearly[y]
        d['reports'] = d['cleaned_reports'] + d['added_reports']
        d['windows'] = sum(w.year == y for w in all_counts)
        d['cell_windows'] = sum(n for w, n in all_counts.items() if w.year == y)
        d['planned_rows_per_lead'] = {str(lead): d['cell_windows'] for lead in LEADS}
        d['planned_rows'] = d['cell_windows'] * len(LEADS)
    primary_rows = sum(window_counts.values()) * len(LEADS)
    sensitivity = {}
    for name, years in [('full', yearly), ('primary', p_years)]:
        added = sum(yearly[y]['added_reports'] for y in years)
        removed = sum(yearly[y]['sensitivity_removed'] for y in years)
        sensitivity[name] = {'added_candidates': added, 'collision_groups': sum(groups[y] for y in years),
                             'removed': removed, 'retained_additions': added-removed}
    return ({'status': 'AMENDED_LABEL_BLIND_PLANNING_NOT_FROZEN', 'seed': SEED, 'leads_minutes': LEADS,
             'added_before_geometry': added_before_geometry, 'primary_reports_removed_by_dedup': 0,
             'full_period_reports': sum(d['reports'] for d in yearly.values()), 'yearly': dict(yearly),
             'primary': {'reports': sum(yearly[y]['reports'] for y in p_years), 'windows': len(window_counts),
                         'cell_windows': sum(window_counts.values()), 'rows': primary_rows, 'event_blocks': len(blocks)},
             'sensitivity': sensitivity, 'sensitivity_same_cell_window_set': True, 'folds': folds,
             'rotations': [{'evaluate': k, 'calibrate': k % 5 + 1,
                            'train': [j for j in range(1, 6) if j not in (k, k % 5 + 1)]} for k in range(1, 6)],
             'blocks': detail, 'feature_availability': None}, ledger, kept)


def main():
    result, ledger, _ = analyze(projected(ROOT / CLEAN, CLEAN_FIELDS), projected(ROOT / TRANS, TRANS_FIELDS))
    if (result['added_before_geometry'], result['full_period_reports'], result['primary']['reports'],
        result['primary']['windows'], result['primary']['cell_windows']) != (6367, 28645, 21215, 6411, 16543):
        raise ValueError('known label-blind cohort acceptance counts changed')
    if (result['sensitivity']['full']['removed'] > 296 or result['sensitivity']['primary']['removed'] > 258):
        raise ValueError('prior label-blind upper bound exceeded')
    result['inputs'] = {path: {'sha256': PINS[path], 'columns': fields}
                        for path, fields in [(CLEAN, CLEAN_FIELDS), (TRANS, TRANS_FIELDS)]}
    result['runtime'] = {'python': sys.version.split()[0], 'pyarrow': pa.__version__}
    result['labels_module_imported'] = any(k.split('.')[-1] == 'labels' for k in sys.modules)
    if result['labels_module_imported']:
        raise ValueError('unexpected labels import')
    out = io.StringIO(newline='')
    writer = csv.DictWriter(out, fieldnames=['window', 'block', 'fold', 'cell_windows'], lineterminator='\n')
    writer.writeheader()
    writer.writerows(ledger)
    (DEST / 'b2_windows.csv').write_text(out.getvalue(), encoding='utf-8')
    (DEST / 'b2_counts_and_folds.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n', encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('status', 'primary', 'sensitivity', 'folds', 'runtime', 'labels_module_imported')}, indent=2))


if __name__ == '__main__':
    main()
