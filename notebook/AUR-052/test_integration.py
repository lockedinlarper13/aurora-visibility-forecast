import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import integration as i


class IntegrationTests(unittest.TestCase):
    def test_future_only_candidate_stays_missing_at_model_boundary(self):
        issue = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for available, expected in ((None, (True, 1)),
                                    (issue + timedelta(seconds=1), (True, 1)),
                                    (issue, (False, 0)),
                                    (issue - timedelta(seconds=1), (False, 0))):
            with self.subTest(available=available):
                trace = i.canary(issue, available)
                self.assertEqual((trace['missing'], trace['indicator']), expected)
                self.assertEqual(trace['selected_value'], None if expected[0] else 7.0)
                self.assertTrue(trace['shared_between_variants'])

    def test_production_is_unimplemented(self):
        with self.assertRaisesRegex(NotImplementedError, 'B1.*B2.*B3.*B6'):
            i.production()

    def test_bridge_separates_scopes_and_matches_exact_fixture_keys(self):
        data = i.load_components()[0].fixture()
        tr = i.schedule(data)
        audit = self.audit(tr)
        primary, forward = i.bridge(data, audit)
        self.assertEqual((len(primary), len(forward)), (3600, 960))
        self.assertEqual(len({(r.case_id, r.lead) for r in primary}), len(primary))
        audit['runs'][0]['predictions'][0]['issue_time'] = '2099-01-01T00:00:00+00:00'
        with self.assertRaisesRegex(ValueError, 'timestamp'):
            i.bridge(data, audit)
        audit = self.audit(tr)
        audit['runs'][0]['predictions'].pop()
        with self.assertRaisesRegex(ValueError, 'coverage'):
            i.bridge(data, audit)

    def test_component_allowlist_fails_closed(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as directory:
            staged = Path(directory)
            for source in Path('vendor').iterdir():
                (staged / source.name).write_bytes(source.read_bytes())
            (staged / 'unexpected.py').write_text('# harmless unexpected file')
            with self.assertRaisesRegex(ValueError, 'membership'):
                i.check_components(staged)
            (staged / 'unexpected.py').unlink()
            (staged / 'aur050.py').write_text('# harmless wrong bytes')
            with self.assertRaisesRegex(ValueError, 'digest'):
                i.check_components(staged)

    def test_model_stage_rejects_input(self):
        p = subprocess.run([sys.executable, '-B', 'vendor/aur050.py', '--input', 'unused'],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn('unrecognized arguments', p.stderr)

    @staticmethod
    def audit(tr):
        runs = []
        for (split, lead), slots in tr.items():
            predictions = [dict(fixture_id=key, lead=lead, event_block=block,
                                valid_time=valid.isoformat(), issue_time=issue.isoformat(),
                                p_history=.4, p_latest=.6, p_climatology=.5, p_geomagnetic=None)
                           for key, (block, valid, issue) in slots.items()]
            runs.append(dict(split=split, lead=lead, predictions=predictions))
        return dict(scope='SYNTHETIC FIXTURE ONLY', runs=runs)


if __name__ == '__main__':
    unittest.main()
