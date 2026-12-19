"""Independent aggregation of projected reports and serialized B2 fold evidence."""
import csv
import ctypes as c
import json
import os
import random
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Decimal, ROUND_FLOOR
from itertools import groupby

# Share the integrity and input-projection boundary, not cohort or grouping code.
from b2_amended import CLEAN, CLEAN_FIELDS, DEST, ROOT, TRANS, TRANS_FIELDS, projected


def parse(t):
    value = datetime.fromisoformat(t)
    return value.replace(tzinfo=UTC) if value.utcoffset() is None else value.astimezone(UTC)


def coords(row):
    return tuple(int(Decimal(row[field]).to_integral_value(rounding=ROUND_FLOOR)) for field in ('st_y', 'st_x'))


def binned(t):
    return datetime.fromtimestamp(int(t.timestamp() // 1800) * 1800, UTC)


def periods(data):
    return [data, [x for x in data if x[0].year >= 2021]]


def verify_sandbox():
    check = c.CDLL('/usr/lib/libsandbox.1.dylib').sandbox_check
    check.argtypes = (c.c_int, c.c_char_p, c.c_int)
    for operation in (b'network-inbound', b'network-outbound'):
        assert check(os.getpid(), operation, 0) == 1
    for operation, path in [(b'file-read-data', ROOT / 'raw/aurorasaurus/future_holdout.csv'),
                            (b'file-read-data', DEST.parent / 'AUR-055/sealed/example.csv'),
                            (b'file-read-data', DEST.parent / 'AUR-047b/plan.csv'),
                            (b'file-write-data', DEST.parent / 'HANDOFF.md'),
                            (b'file-write-data', ROOT / 'tasks/OVERNIGHT/STATE.json')]:
        assert check(os.getpid(), operation, 1, c.c_char_p(os.fsencode(path))) == 1
    print('PASS sandbox policy queries: deny inbound/outbound, project holdout paths, B1 read and shared writes (no packet or test file access)')


def main():
    verify_sandbox()
    result = json.loads((DEST / 'b2_counts_and_folds.json').read_text())
    previous = json.loads((DEST / 'provisional_counts_and_folds.json').read_text())
    with (DEST / 'b2_windows.csv').open(newline='') as f:
        ledger = list(csv.DictReader(f))
    clean = projected(ROOT / CLEAN, CLEAN_FIELDS)
    trans = projected(ROOT / TRANS, TRANS_FIELDS)
    cleaned_ids = {row['obs_id'] for row in clean}
    rows = [(parse(r['time_start']), r) for r in clean if abs(Decimal(r['st_y'])) < Decimal('89.9')]
    extra = []
    for r in trans:
        if (r['obs_id'] not in cleaned_ids and r['sky_id'] in ['brig', 'clou'] and r['time_end']
                and abs(Decimal(r['st_y'])) < Decimal('89.9')):
            t, end = parse(r['time_start']), parse(r['time_end'])
            if (end - t).total_seconds() < 43200:
                extra.append((t, r))

    # Exact start is part of the duplicate key, so window equality is implied;
    # exact end and start also imply equality of their derived duration.
    def key(tr):
        t, r = tr
        return (t, parse(r['time_end']), coords(r), r['on_going'], r['types'], r['activities_id'], r['sky_id'],
                r['colors'], r['address_country'], r['height_id'], r['address_state'])

    for name, selection in zip(('full', 'primary'), periods(extra)):
        sizes = [sum(1 for _ in g) for _, g in groupby(sorted(selection, key=key), key=key)]
        measured = {'added_candidates': len(selection), 'removed': len(selection)-len(sizes),
                    'collision_groups': sum(n > 1 for n in sizes), 'retained_additions': len(sizes)}
        assert measured == result['sensitivity'][name], (name, measured)
    print('PASS independent sensitivity group counts (sorted groups, Decimal floor, UTC normalized keys)')

    full = rows + extra
    assert all(t.date().isoformat() <= '2025-08-02' for t, r in full)
    windows = Counter(w for w, _ in {(binned(t), coords(r)) for t, r in full})
    by_year_reports = Counter(t.year for t, r in full)
    assert by_year_reports == {int(y): v['reports'] for y, v in result['yearly'].items()}
    for y, entry in result['yearly'].items():
        by_window = [n for w, n in windows.items() if str(w.year) == y]
        assert entry['windows'] == len(by_window)
        assert entry['cell_windows'] == sum(by_window)
        assert set(entry['planned_rows_per_lead']) == {'30', '60', '90', '120', '180'}
        assert set(entry['planned_rows_per_lead'].values()) == {sum(by_window)}
        assert entry['planned_rows'] == 5 * sum(by_window)
    primary = {w: n for w, n in windows.items() if w.year >= 2021}
    assert len(ledger) == len(primary) == len({r['window'] for r in ledger})
    assert primary == {parse(r['window']): int(r['cell_windows']) for r in ledger}
    assert sorted(primary) == [parse(r['window']) for r in ledger]
    assert result['primary'] == {'reports': sum(n for y, n in by_year_reports.items() if y >= 2021),
                                 'windows': len(primary), 'cell_windows': sum(primary.values()),
                                 'rows': 5 * sum(primary.values()), 'event_blocks': len(result['blocks'])}
    assert by_year_reports == {int(y): v for y, v in previous['yearly_reports'].items()}
    print('PASS independent planned counts and every primary time-window cell count; exact match with earlier no-dedup yearly counts')

    block_number = 0
    last = datetime.min.replace(tzinfo=UTC)
    for r in ledger:
        w = parse(r['window'])
        if w - last >= timedelta(hours=24):
            block_number += 1
        assert int(r['block']) == block_number
        last = w
    reconstructed = []
    for bid, group in groupby(ledger, key=lambda r: int(r['block'])):
        entries = list(group)
        fold, = {int(r['fold']) for r in entries}
        reconstructed.append({'block': bid, 'first': entries[0]['window'], 'last': entries[-1]['window'],
                              'fold': fold, 'rows': 5 * sum(int(r['cell_windows']) for r in entries), 'windows': len(entries)})
    assert reconstructed == result['blocks'] == sorted(previous['assignment'], key=lambda b: b['block'])
    order = list(range(1, block_number+1))
    random.Random(20261206).shuffle(order)
    rank = {bid: i for i, bid in enumerate(order)}
    totals = {f: Counter() for f in range(1, 6)}
    for b in sorted(reconstructed, key=lambda x: (-x['rows'], rank[x['block']])):
        f = sorted(totals, key=lambda f: (totals[f]['rows'], f))[0]
        assert b['fold'] == f
        totals[f].update(rows=b['rows'], windows=b['windows'], cell_windows=b['rows']//5, blocks=1)
    assert result['folds'] == [dict(fold=f, **totals[f]) for f in totals]
    for rotation in result['rotations']:
        i, j, training = rotation['evaluate'], rotation['calibrate'], rotation['train']
        assert j == 1 + i % 5 and sorted([i, j, *training]) == [1, 2, 3, 4, 5]
    assert [r['evaluate'] for r in result['rotations']] == [1, 2, 3, 4, 5]
    assert result['labels_module_imported'] is False and result['feature_availability'] is None
    print('PASS all block gaps, non-splitting, exact previous assignment agreement, row-greedy folds, and all rotations')


if __name__ == '__main__':
    main()
