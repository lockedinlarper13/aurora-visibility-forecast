import unittest
from datetime import UTC, datetime, timedelta


class B2Acceptance(unittest.TestCase):
    def test_amendment_end_to_end(self):
        from b2_amended import analyze

        t = datetime(2021, 1, 1, 0, 29, 59, tzinfo=UTC)

        def row(i, start=t, submission=t, lat='-0.01', lon='-1.01', hours=1, sky='clou'):
            return dict(obs_id=str(i), raw_row_num=str(i), time_start=start.isoformat(),
                        time_end=(start+timedelta(hours=hours)).isoformat(),
                        timestamp=submission.isoformat(), st_y=lat, st_x=lon,
                        sky_id=sky, address_state='x', height_id='', address_country='y',
                        colors='', activities_id='', types='', on_going='0')

        clean = [row(1), row(2, t+timedelta(minutes=1410)), row(3, t+timedelta(minutes=2850))]
        added = [row(1), row(10, submission=t+timedelta(seconds=1)), row(9), row(8),
                 row(20, lat='0.01'), row(21, lon='-0.99'), row(22, hours=12),
                 row(23, sky='clea'), row(24, lat='89.9'), row(25, t+timedelta(seconds=1)),
                 row(26, datetime(2025, 8, 2, 23, 59, tzinfo=UTC))]
        result, window_ledger, kept = analyze(clean, added)
        self.assertEqual(kept, {8, 20, 21, 25, 26})
        self.assertEqual(result['sensitivity']['primary']['removed'], 2)
        self.assertEqual(result['primary']['reports'], 10)
        self.assertEqual(result['primary']['windows'], 5)
        self.assertEqual(result['primary']['cell_windows'], 7)
        self.assertEqual(result['primary']['rows'], 35)
        self.assertEqual(result['primary']['event_blocks'], 3)
        self.assertEqual(window_ledger[0]['window'], '2021-01-01T00:00:00+00:00')
        self.assertEqual(window_ledger[0]['cell_windows'], 3)
        self.assertEqual(sum(f['rows'] for f in result['folds']), 35)
        self.assertEqual(result['rotations'][4], {'evaluate': 5, 'calibrate': 1, 'train': [2, 3, 4]})
        self.assertEqual(analyze(clean[::-1], added[::-1]), (result, window_ledger, kept))

    def test_parser_rejects_label_and_unknown_before_open(self):
        from b2_amended import projected, ROOT, CLEAN

        for field in ('see_aurora', 'comment', 'not_a_column'):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'projection'):
                projected(ROOT / CLEAN, ('obs_id', field))
        with self.assertRaisesRegex(ValueError, 'input path'):
            projected(ROOT / 'raw/not_allowlisted.csv', ('obs_id',))

    def test_projected_fixture_does_not_convert_outcome(self):
        from b2_amended import projected_fixture

        self.assertEqual(projected_fixture(b'obs_id,see_aurora\n1,NOT_A_BOOLEAN\n', ('obs_id',)), [{'obs_id': '1'}])

    def test_post_cutoff_start_rejected(self):
        from b2_amended import analyze

        with self.assertRaisesRegex(ValueError, 'observation period'):
            analyze([{'obs_id': '1', 'time_start': '2025-08-03T00:00:00+00:00'}], [])


if __name__ == '__main__':
    unittest.main()
