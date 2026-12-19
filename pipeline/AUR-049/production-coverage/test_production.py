"""AUR-049 production-coverage tests (Aurora venv, run inside production.sb).

Fixture tests (no project data): timing cutoffs through the production adapters + pinned b3,
label-column exclusion. Production checks (need PC_OUT=<run dir>): original-cell trace
equality, GFS selection cross-check against the independent source-balance ledger, output schema.
"""
import csv
import io
import json
import math
import os
import sys
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

import pc_common as pc
import stage_features as sf

HERE = Path(__file__).resolve().parent
TMP = HERE / 'tmp'
b3 = pc.load_b3()
M = timedelta(minutes=1)


def no_geo(*_):
    return (None,) * 5


# ------------------------------------------------------------------ timing cutoff fixtures
class TimingCutoff(unittest.TestCase):
    base = datetime(2024, 1, 1, tzinfo=UTC)

    def omni(self, fill):
        n = 24 * 60
        arrs = {k: np.full(n, np.nan) for k in sf.OMNI_VARS}
        for k, v in fill.items():
            for idx, val in v:
                arrs[k][idx] = val
        return arrs

    def build(self, arrs, issue, intervals=(), cycles=None, window=None):
        window = window or issue + timedelta(minutes=60)
        streams = sf.omni_streams(arrs, issue, base=self.base, cutoff=self.base + timedelta(days=2))
        return b3.row((60, -10), window, (window - issue) // M, streams, list(intervals), cycles or {}, no_geo)

    def test_measured_tag_equal_to_issue_used_one_minute_late_excluded(self):
        issue = self.base + timedelta(hours=10)
        k = (issue - self.base) // M
        CANARY = 9.9e9
        arrs = self.omni({'bz': [(k, -5.0), (k + 1, CANARY)], 'ae': [(k + 1, CANARY)]})
        _, latest, hist, prov = self.build(arrs, issue)
        self.assertEqual(latest['bz'], -5.0)
        self.assertEqual(prov['measured']['bz'], issue)
        self.assertIsNone(latest['ae'])                     # only a post-issue value exists
        vals = [v for v in {**latest, **hist}.values() if isinstance(v, float)]
        self.assertNotIn(CANARY, vals)
        self.assertTrue(all(abs(v) < 1e9 for v in vals))

    def test_ten_minute_fallback_boundary(self):
        issue = self.base + timedelta(hours=10)
        k = (issue - self.base) // M
        _, latest, _, prov = self.build(self.omni({'speed': [(k - 10, 400.0)]}), issue)
        self.assertEqual((latest['speed'], prov['measured']['speed']), (400.0, issue - 10 * M))
        _, latest, _, _ = self.build(self.omni({'speed': [(k - 11, 400.0)]}), issue)
        self.assertIsNone(latest['speed'])
        self.assertTrue(latest['speed_missing'])

    def test_rolling_window_excludes_future_and_half_coverage_rule(self):
        issue = self.base + timedelta(hours=10)
        k = (issue - self.base) // M
        # exactly 15 of 30 minutes in (t-30, t] present -> defined; 14 -> missing
        rows15 = [(k - j, -2.0) for j in range(15)] + [(k + j, -100.0) for j in range(1, 30)]
        _, _, hist, prov = self.build(self.omni({'bz': rows15}), issue)
        self.assertEqual(hist['bz_mean_30'], -2.0)
        self.assertEqual(prov['rolling']['bz_mean_30']['last'], issue)
        rows14 = [(k - j, -2.0) for j in range(14)] + [(k + 1, -100.0)]
        _, _, hist, _ = self.build(self.omni({'bz': rows14}), issue)
        self.assertIsNone(hist['bz_mean_30'])

    def test_kp_interval_end_cutoff(self):
        end = datetime(2024, 5, 10, 0, tzinfo=UTC)
        intervals = [(end - timedelta(hours=3), 1.0), (end, 2.0), (end + timedelta(hours=3), 9.0)]
        issue = end + timedelta(minutes=60)            # exact cutoff: interval end == issue - 60 min -> used
        ends = [e for e, _ in intervals]
        window = sf.kp_window(intervals, ends, issue)
        self.assertIn(intervals[-1], window)           # future interval is passed to the builder ...
        r = b3.row((60, -10), issue + 60 * M, 60, {}, window, {}, no_geo)
        self.assertEqual((r[1]['kp'], r[3]['kp']['latest']), (2.0, end))   # ... and never wins
        self.assertEqual(r[2]['kp_previous_1'], 1.0)
        # one second earlier -> the previous interval
        self.assertEqual(b3.kp(intervals, issue - timedelta(seconds=1)), (end - timedelta(hours=3), 1.0))

    def test_kp_parser_skips_post_cutoff_lines_without_decoding(self):
        good = '250802' + '2623' + '22' + '1330201710102017' + '137  5 15  7  6  4  4  7  6  70.31'
        bad = '250803' + '2623' + '22' + 'XXXXXXXXXXXXXXXX' + 'garbage'
        out = pc.parse_kp_wdc('# header\n' + good + '\n' + bad + '\n', 2025)
        self.assertEqual(len(out), 8)
        self.assertEqual(out[0], (datetime(2025, 8, 2, 3, tzinfo=UTC), 4 / 3))
        self.assertEqual(out[1][1], 3.0)                   # 13 -> 1+ (4/3); 30 -> 3o
        self.assertAlmostEqual(out[3][1], 5 / 3)           # 17 -> 2-
        self.assertEqual(out[-1][0], datetime(2025, 8, 3, tzinfo=UTC))
        with self.assertRaises(ValueError):
            pc.parse_kp_wdc(bad + '\n', 2025, keep_before=datetime(2026, 1, 1, tzinfo=UTC))

    def test_gfs_init_plus_240_cutoff(self):
        init = datetime(2024, 5, 10, 0, tzinfo=UTC)
        target = datetime(2024, 5, 10, 5, 0, tzinfo=UTC)
        older = init - timedelta(hours=6)
        admitted = {('2024051000', 5), ('2024050918', 11)}
        exact = init + timedelta(minutes=240)
        self.assertEqual(pc.select_cycle(target, exact, admitted), (('2024051000', 5),))
        self.assertEqual(pc.select_cycle(target, exact - timedelta(seconds=1), admitted), (('2024050918', 11),))
        # b3 agrees on the same cycles dict
        cycles = {init: {target: 50.0}, older: {target: 10.0}}
        self.assertEqual(b3.gfs(cycles, exact, target)[0], init)
        self.assertEqual(b3.gfs(cycles, exact - timedelta(seconds=1), target)[0], older)

    def test_gfs_half_hour_needs_both_endpoints_same_cycle_and_24h_limit(self):
        target = datetime(2024, 5, 10, 5, 30, tzinfo=UTC)
        issue = datetime(2024, 5, 10, 4, 30, tzinfo=UTC)
        full = {('2024051000', 5), ('2024051000', 6), ('2024050918', 11), ('2024050918', 12)}
        self.assertEqual(pc.select_cycle(target, issue, full), (('2024051000', 5), ('2024051000', 6)))
        self.assertEqual(pc.select_cycle(target, issue, full - {('2024051000', 6)}),
                         (('2024050918', 11), ('2024050918', 12)))
        self.assertIsNone(pc.select_cycle(target, issue, {('2024051000', 5), ('2024050918', 12)}))   # no mixing
        # 24 h limit: a cycle older than issue-24h is never a candidate
        opts = pc.candidates(target, issue)
        self.assertTrue(all(issue - pc.cycle_dt(o[0][0]) <= timedelta(hours=24) for o in opts))
        self.assertTrue(all(pc.cycle_dt(o[0][0]) + timedelta(minutes=240) <= issue for o in opts))

    def test_geometry_uses_no_data_input(self):
        calls = []

        def prov(c, h, t):
            calls.append((c, h, t))
            return (1.0, 2.0, 0.5, 60.0, 23.0)
        w = datetime(2024, 5, 10, 3, 30, tzinfo=UTC)
        _, latest, _, timing = b3.row((56, -112), w, 90, {}, [], {}, prov)
        self.assertEqual(calls, [((56.5, -111.5), 0, w + timedelta(minutes=15))])
        self.assertEqual(latest['mlt'], 23.0)


# ------------------------------------------------------------------ label-column exclusion fixtures
class LabelExclusion(unittest.TestCase):
    def setUp(self):
        TMP.mkdir(exist_ok=True)
        self.path = TMP / 'fixture_with_label.csv'
        self.path.write_text('obs_id,time_start,st_y,st_x,see_aurora,comment\n'
                             '1,2024-05-10T03:05:00+00:00,56.2,-111.7,True,secret\n'
                             '2,2024-05-10T03:10:00+00:00,56.9,-111.1,False,secret\n')

    def tearDown(self):
        self.path.unlink(missing_ok=True)

    def test_label_projection_rejected_before_open(self):
        missing = TMP / 'does_not_exist.csv'
        for fields in (('obs_id', 'see_aurora'), ('see_aurora',), ('obs_id', 'comment')):
            with self.assertRaises(pc.InputError):            # InputError, not FileNotFoundError
                pc.read_projected(missing, fields, fields + ('see_aurora',), verify=False)

    def test_label_never_materialised_from_file_that_contains_it(self):
        rows, info = pc.read_projected(self.path, pc.CLEAN_FIELDS, pc.CLEAN_FIELDS, verify=False)
        self.assertEqual(info['columns'], list(pc.CLEAN_FIELDS))
        self.assertTrue(all('see_aurora' not in r and 'comment' not in r for r in rows))
        self.assertNotIn('True', [v for r in rows for v in r.values()])

    def test_projected_fields_exclude_label(self):
        self.assertNotIn('see_aurora', pc.CLEAN_FIELDS + pc.TRANS_FIELDS)
        self.assertFalse(pc.FORBIDDEN_COLUMNS & set(pc.CLEAN_FIELDS + pc.TRANS_FIELDS))

    def test_no_labels_module(self):
        self.assertFalse(pc.labels_module_loaded())


# ------------------------------------------------------------------ production-output checks
OUT = os.environ.get('PC_OUT')


@unittest.skipUnless(OUT, 'PC_OUT not set')
class ProductionOutput(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import pyarrow.parquet as pq
        cls.out = HERE / OUT
        cls.ft = pq.read_table(cls.out / 'features.parquet')
        cls.pv = pq.read_table(cls.out / 'provenance.parquet')
        cls.summary = json.loads((cls.out / 'summary.json').read_text())

    def row(self, table, win, lead, la, lo):
        d = table.to_pydict()
        hits = [i for i in range(table.num_rows) if d['window_start_utc'][i] == win and d['lead_min'][i] == lead
                and d['cell_lat_south'][i] == la and d['cell_lon_west'][i] == lo]
        self.assertEqual(len(hits), 1)
        return {k: d[k][hits[0]] for k in d}

    def test_original_cell_trace_values_match(self):
        trace = json.loads(Path('/Users/leo/Aurora_Prepublication/AUR-049/original-cell-trace/trace.json').read_text())
        la, lo = trace['locator']['cell_south_west_degrees']
        win = datetime(2024, 5, 10, 3, tzinfo=UTC)
        r = self.row(self.ft, win, 60, la, lo)
        self.assertEqual(r['issue_utc'], datetime(2024, 5, 10, 2, tzinfo=UTC))
        expected = {**trace['latest_only'], **trace['history_additions']}
        self.assertEqual(len(expected), 2 * 42)
        mism = {k: (r[k], v) for k, v in expected.items() if r[k] != v}
        self.assertEqual(mism, {})
        p = self.row(self.pv, win, 60, la, lo)
        self.assertEqual(p['gfs_init_utc'], datetime(2024, 5, 9, 18, tzinfo=UTC))
        self.assertEqual(p['kp_latest_interval_end_utc'], datetime(2024, 5, 10, 0, tzinfo=UTC))
        print(f'\noriginal-cell trace: {len(expected)} values/indicators equal; cloud={r["cloud_left"]}, '
              f'mlat={r["mlat"]!r}', file=sys.stderr)

    def test_gfs_selection_matches_source_balance_ledger(self):
        ledger = {}
        with open('/Users/leo/Aurora_Prepublication/AUR-049/source-balance/result-extra/window_lead_coverage.csv', newline='') as f:
            for r in csv.DictReader(f):
                ledger[(datetime.fromisoformat(r['window_utc']), int(r['lead']))] = r['selected']
        d = self.pv.to_pydict()
        mine = {}
        for i in range(self.pv.num_rows):
            k = (d['window_start_utc'][i], d['lead_min'][i])
            init = d['gfs_init_utc'][i]
            if init is None:
                s = ''
            else:
                hs = sorted({int((d['gfs_valid_left_utc'][i] - init) / timedelta(hours=1)),
                             int((d['gfs_valid_right_utc'][i] - init) / timedelta(hours=1))})
                s = ';'.join(f'{init:%Y%m%d%H}/f{h:03d}' for h in hs)
            self.assertEqual(mine.setdefault(k, s), s)        # same selection for every cell in a window-lead
        self.assertEqual(len(mine), 32055)
        self.assertEqual(mine, ledger)

    def test_schema_label_free_and_complete(self):
        names = self.ft.column_names
        self.assertNotIn('see_aurora', names)
        self.assertFalse({'cohort_source', 'composition', 'sky_id', 'obs_id'} & set(names))
        self.assertEqual(self.ft.num_rows, 82715)
        self.assertFalse(self.summary['labels_module_imported'])
        self.assertFalse(self.summary['outcome_column_loaded'])
        fs = self.summary['feature_sets']
        self.assertEqual(names[:5], ['window_start_utc', 'issue_utc', 'lead_min', 'cell_lat_south', 'cell_lon_west'])
        self.assertEqual(names[5:5 + 42], fs['latest_only'] + fs['history_additions'])

    def test_knowability_on_every_row(self):
        d = self.ft.to_pydict()
        p = self.pv.to_pydict()
        for i in range(self.ft.num_rows):
            t = d['issue_utc'][i]
            self.assertEqual(t, d['window_start_utc'][i] - timedelta(minutes=d['lead_min'][i]))
            if p['gfs_init_utc'][i] is not None:
                self.assertLessEqual(p['gfs_init_utc'][i] + timedelta(minutes=240), t)
                self.assertLessEqual(t - p['gfs_init_utc'][i], timedelta(hours=24))
            if p['kp_latest_interval_end_utc'][i] is not None:
                self.assertLessEqual(p['kp_latest_interval_end_utc'][i], t - timedelta(minutes=60))
            if p['omni_latest_tag_max_utc'][i] is not None:
                self.assertLessEqual(p['omni_latest_tag_max_utc'][i], t)
            self.assertLess(t, pc.DATA_CUTOFF)


if __name__ == '__main__':
    unittest.main()
