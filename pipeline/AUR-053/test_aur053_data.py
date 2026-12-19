"""AUR-053 unit tests, data side (Aurora venv; synthetic fixtures only — no real labels read).
Run: sh sbx.sh /Users/leo/Aurora_Data_v3/.venv/bin/python -B -m unittest -v test_aur053_data
"""
import re
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

import common as c
import labels as L

OUT = L.OUTCOME_COLUMN
T0 = datetime(2024, 5, 10, 3, 0, tzinfo=UTC)


def csv_bytes(header, rows):
    return ('\n'.join([','.join(header)] + [','.join(map(str, r)) for r in rows]) + '\n').encode()


def crow(rr, obs, ts, te, lat, lon):
    return {'raw_row_num': str(rr), 'obs_id': obs, 'time_start': ts, 'time_end': te, 'st_y': str(lat), 'st_x': str(lon)}


def trow(rr, obs, ts, te, lat, lon, sky='clou', stamp='2024-05-10T05:00:00Z', key=('s', 'h', 'c', 'col', 'a', 't', 'n')):
    d = crow(rr, obs, ts, te, lat, lon)
    d.update(timestamp=stamp, sky_id=sky)
    for f, v in zip([k for k in c.KEY_FIELDS if k != 'sky_id'], key):
        d[f] = v
    return d


class LabelRules(unittest.TestCase):
    def test_outcome_encodings(self):
        for v, want in [('True', True), ('true', True), ('1', True), ('False', False), ('0', False), ('', None),
                        ('nan', None), (None, None)]:
            self.assertIs(L.parse_outcome(v), want)
        with self.assertRaises(c.InputError):
            L.parse_outcome('maybe')

    def test_any_drop_mixed_majority_and_missing(self):
        cws = {'A': ['t1', 'f1', 'n1'], 'B': ['n2'], 'C': ['f2', 'f3', 't2'], 'D': ['t3', 't4', 'f4'], 'E': ['f5']}
        oc = {'t1': True, 't2': True, 't3': True, 't4': True, 'f1': False, 'f2': False, 'f3': False, 'f4': False,
              'f5': False, 'n1': None, 'n2': None}
        anyl, st = L.aggregate(cws, oc, 'any')
        self.assertEqual(anyl, {'A': 1, 'B': None, 'C': 1, 'D': 1, 'E': 0})
        self.assertEqual((st['reports_missing_outcome'], st['cellwindows_all_missing'], st['cellwindows_mixed']), (2, 1, 3))
        self.assertEqual(L.aggregate(cws, oc, 'drop_mixed')[0], {'A': None, 'B': None, 'C': None, 'D': None, 'E': 0})
        maj, st = L.aggregate(cws, oc, 'majority')
        self.assertEqual(maj, {'A': None, 'B': None, 'C': 0, 'D': 1, 'E': 0})
        self.assertEqual(st['cellwindows_majority_tie'], 1)

    def test_read_outcomes_projection_gate_and_holdout_guard(self):
        gate = L.freeze_gate()
        self.assertEqual(gate['protocol_frozen_commit'], c.FROZEN_COMMIT)
        header = ['raw_row_num', 'obs_id', OUT, 'comment', 'time_start']
        data = csv_bytes(header, [[1, 'a', 'True', 'x', '2024-05-10T03:10:00Z'], [2, 'b', 'False', 'y', '2025-08-02T23:59:59Z'],
                                  [3, 'c', '', 'z', '2021-01-01T00:00:00Z']])
        out, info = L.read_outcomes(Path('/nonexistent'), 'C', gate, data=data)
        self.assertEqual(out, {('C', 1): True, ('C', 2): False, ('C', 3): None})
        bad = csv_bytes(header, [[1, 'a', 'True', 'x', '2025-08-03T00:00:00Z']])
        with self.assertRaisesRegex(c.InputError, 'sealed holdout'):
            L.read_outcomes(Path('/nonexistent'), 'C', gate, data=bad)
        with self.assertRaises(L.LabelGateError):
            L.read_outcomes(Path('/nonexistent'), 'C', {'head_at_or_after_tag': False}, data=data)
        with self.assertRaises(c.InputError):
            L.read_outcomes(Path('/nonexistent'), 'C', gate, data=csv_bytes(header, [[1, 'a', 'yes?', 'x', '2024-01-01T00:00:00Z']]))


class LabelBlindCohort(unittest.TestCase):
    def test_reader_never_materialises_outcome_and_guards_holdout(self):
        header = ['raw_row_num', 'obs_id', OUT, 'time_start', 'time_end', 'st_y', 'st_x']
        data = csv_bytes(header, [[1, 'a', 'True', '2024-05-10T03:10:00Z', '', '60', '-100']])
        rows = c.read_reports_projected(None, c.CLEAN_FIELDS, data=data)
        self.assertEqual(set(rows[0]), set(c.CLEAN_FIELDS))
        with self.assertRaises(c.InputError):
            c.read_reports_projected(None, c.CLEAN_FIELDS + (OUT,), data=data)
        late = csv_bytes(header, [[1, 'a', 'True', '2025-08-03T00:00:00Z', '', '60', '-100']])
        with self.assertRaisesRegex(c.InputError, 'sealed holdout'):
            c.read_reports_projected(None, c.CLEAN_FIELDS, data=late)

    def test_weather_inclusive_rules_windows_and_cells(self):
        clean = [crow(1, 'o1', '2021-01-01T00:29:59Z', '', -0.01, -1.01), crow(2, 'o2', '2024-05-10T03:00:00Z', '', 89.9, 0),
                 crow(3, 'o3', '2020-12-31T23:59:59Z', '', 50, 10)]
        trans = [trow(10, 'o1', '2021-01-01T00:00:00Z', '2021-01-01T01:00:00Z', 1, 1),          # in cleaned -> skip
                 trow(11, 'x1', '2024-05-10T03:00:00Z', '2024-05-10T15:00:00Z', 1, 1),          # exactly 12 h -> skip
                 trow(12, 'x2', '2024-05-10T03:00:00Z', '2024-05-10T14:59:59Z', 45.49, 7.99),   # kept
                 trow(13, 'x3', '2024-05-10T03:00:00Z', '2024-05-10T04:00:00Z', 1, 1, sky='clea'),  # sky -> skip
                 trow(14, 'x4', '2024-05-10T03:00:00Z', '', 1, 1)]                               # no end -> skip
        reps = c.load_reports(clean, trans)
        self.assertEqual(sorted(r['rid'] for r in reps), [('A', 12), ('C', 1), ('C', 3)])
        cws, info = c.cohort(reps, 'primary')
        self.assertEqual(list(cws), [(datetime(2021, 1, 1, tzinfo=UTC), -1, -2), (T0, 45, 7)])
        self.assertEqual(list(c.cohort(reps, 'grid05')[0])[1], (T0, 90, 15))
        self.assertEqual(list(c.cohort(reps, 'grid2')[0])[0], (datetime(2021, 1, 1, tzinfo=UTC), -1, -1))
        self.assertEqual(len(c.cohort(reps, 'full')[0]), 3)
        self.assertEqual(list(c.cohort(reps, 'cleaned')[0]), [(datetime(2021, 1, 1, tzinfo=UTC), -1, -2)])

    def test_short30_rule(self):
        clean = [crow(1, 'a', '2024-05-10T03:00:00Z', '2024-05-10T03:30:00Z', 60, 10),
                 crow(2, 'b', '2024-05-10T03:00:00Z', '2024-05-10T03:30:01Z', 61, 10),
                 crow(3, 'c', '2024-05-10T03:00:00Z', '2024-05-10T02:59:00Z', 62, 10),
                 crow(4, 'd', '2024-05-10T03:00:00Z', '', 63, 10)]
        cws, info = c.cohort(c.load_reports(clean, []), 'short30')
        self.assertEqual(list(cws.values()), [[('C', 1)]])
        self.assertEqual(info['duration_exclusions'], {'no_time_end': 1, 'negative_duration': 1, 'over_30_min': 1})

    def test_label_blind_dedup_worked_trace(self):
        ts, te = '2021-01-01T00:29:59Z', '2021-01-01T01:00:00Z'
        trans = [trow(8, 'x8', ts, te, -0.01, -1.01, stamp='2021-01-01T02:00:00Z'),
                 trow(9, 'x9', ts, te, -0.01, -1.01, stamp='2021-01-01T02:00:00Z'),
                 trow(10, 'x10', ts, te, -0.01, -1.01, stamp='2021-01-01T03:00:00Z'),
                 trow(11, 'x11', ts, te, 5.5, 5.5, stamp='2021-01-01T03:00:00Z')]
        kept, removed = c.dedup_added(c.load_reports([], trans))
        self.assertEqual((sorted(r['rid'][1] for r in kept), removed), ([8, 11], 2))

    def test_blocks_gap_exactly_24h_and_rotation(self):
        w = [T0, T0 + timedelta(hours=23, minutes=30), T0 + timedelta(hours=47, minutes=30)]
        bow, fob, folds = c.blocks_and_folds([(x, 0, 0) for x in w])
        self.assertEqual([bow[x] for x in w], [1, 1, 2])
        self.assertEqual(c.rotation(5), {'evaluate': 5, 'calibrate': 1, 'train': [2, 3, 4]})
        self.assertEqual([c.forward_role(datetime(*d, tzinfo=UTC)) for d in
                          [(2023, 12, 31, 23, 30), (2024, 1, 1), (2024, 6, 30, 23, 30), (2024, 7, 1), (2025, 8, 2, 23, 30)]],
                         [0, 1, 1, 2, 2])


class StaticAndSelection(unittest.TestCase):
    def test_only_labels_py_reads_the_outcome(self):
        here = Path(__file__).resolve().parent
        hits = sorted(p.name for p in here.glob('*.py') if OUT in p.read_text())
        self.assertEqual(hits, ['labels.py'])
        for p in here.glob('*.py'):
            if p.name not in ('labels.py', 'assemble.py', 'run_all.py') and not p.name.startswith('test_'):
                self.assertIsNone(re.search(r'^\s*(import labels|from labels|import labels as)', p.read_text(), re.M), p.name)

    def test_gfs_delay_boundary_and_grid_index(self):
        import features as F
        pc = F.pc
        win = datetime(2024, 5, 10, 6, 0, tzinfo=UTC)
        cyc = datetime(2024, 5, 10, 0, tzinfo=UTC)
        adm = {(cyc.strftime('%Y%m%d%H'), 6): 1, ((cyc - timedelta(hours=6)).strftime('%Y%m%d%H'), 12): 1}
        self.assertEqual(pc.select_cycle(win, cyc + timedelta(minutes=180), adm, 180), ((cyc.strftime('%Y%m%d%H'), 6),))
        self.assertEqual(pc.select_cycle(win, cyc + timedelta(minutes=180) - timedelta(seconds=1), adm, 180)[0][0],
                         (cyc - timedelta(hours=6)).strftime('%Y%m%d%H'))
        self.assertEqual(pc.select_cycle(win, cyc + timedelta(minutes=210), adm, 240)[0][0],
                         (cyc - timedelta(hours=6)).strftime('%Y%m%d%H'))
        self.assertEqual(F.grid_index_centre(45.25, -99.75), int((90 - 45.25) / .25) * 1440 + int((260.25) / .25))
        self.assertEqual(F.grid_index_centre(1.0, 1.0), 356 * 1440 + 4)
        with self.assertRaises(c.InputError):
            F.grid_index_centre(45.1, 0)

    def test_analysis_order_matches_aur054_plan(self):
        import sys
        sys.path.insert(0, str(c.PRE / 'AUR-054'))
        from aur054.schema import SENSITIVITY_PLAN
        import assemble as A
        self.assertEqual([a[0] for a in A.ANALYSES], ['primary'] + [p[0] for p in SENSITIVITY_PLAN])


if __name__ == '__main__':
    unittest.main()
