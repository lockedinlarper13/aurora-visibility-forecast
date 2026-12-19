"""AUR-054-real tests for the adapter, the trace origins and Gate B8 (run inside offline.sb with RUN = AUR-053/run1).

Real-run inputs are only READ (run1, the complete-but-interrupted run). Fixture run directories are built under
.build/tmp from symlinks to run1 files; the "complete" fixture clones S6 as S7-S9 purely to exercise the final-mode
code path. Its outputs are plumbing checks, never results, and are deleted after the test.
"""
import copy
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from b8 import adapter, gate_b8
from aur054.build import build
from aur054.schema import validate
import verify_trace

HERE = Path(__file__).resolve().parent
RUN1 = Path('/Users/leo/Aurora_Prepublication/AUR-053/run1')
PROTOCOL = '/Users/leo/Aurora_Prepublication/protocol.md'
SCRATCH = HERE / '.build' / 'tmp'


def tmpdir():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(dir=SCRATCH))


def fixture_run(root, clone_missing=False, with_results=False, name='fixture_run'):
    """A run directory of symlinks to run1 files (optionally S7-S9 cloned from S6) + optional results.json."""
    run = root / name
    for sub in ('reports', 'analyses', 'predictions', 'models/primary'):
        (run / sub).mkdir(parents=True)
    for aid in adapter.present_analyses(RUN1):
        os.symlink(RUN1 / f'reports/{aid}.json', run / f'reports/{aid}.json')
        os.symlink(RUN1 / f'analyses/{aid}.npz', run / f'analyses/{aid}.npz')
        os.symlink(RUN1 / f'predictions/{aid}_predictions.csv.gz', run / f'predictions/{aid}_predictions.csv.gz')
    os.symlink(RUN1 / 'reports/primary_all_five_intersection.json', run / 'reports/primary_all_five_intersection.json')
    os.symlink(RUN1 / 'models/primary/predictions.npz', run / 'models/primary/predictions.npz')
    if clone_missing:
        for aid in ('S7', 'S8', 'S9'):
            os.symlink(RUN1 / 'reports/S6.json', run / f'reports/{aid}.json')
            os.symlink(RUN1 / 'analyses/S6.npz', run / f'analyses/{aid}.npz')
            os.symlink(RUN1 / 'predictions/S6_predictions.csv.gz', run / f'predictions/{aid}_predictions.csv.gz')
    log = (RUN1 / 'run_log.txt').read_text()
    if with_results:
        meta = adapter.read_log_meta(RUN1)
        res = adapter.rebuild(run, adapter.present_analyses(run), meta)
        res['meta']['run_end_utc'] = '2099-01-01T00:00:00Z'
        (run / 'results.json').write_text(json.dumps(res, indent=1, sort_keys=True, allow_nan=False) + '\n')
        (run / 'run_record.json').write_text('{"fixture": "plumbing only"}\n')
        log += (f'2099-01-01T00:00:01Z results.json written and validated against AUR-054 schema aur054-results/1\n'
                f'2099-01-01T00:00:02Z END {meta["run_id"]} runtime 0 s\n')
    (run / 'run_log.txt').write_text(log)
    (root / 'logs').mkdir(exist_ok=True)
    (root / 'logs' / f'{name}.time.log').write_text('run_start_utc 2099-01-01T00:00:00Z\nrun_end_utc 2099-01-01T00:00:03Z exit 0\n')
    return run


class AdapterTests(unittest.TestCase):
    def test_run1_test_mode_marks_missing_analyses(self):
        r = adapter.adapt(RUN1, 'test')
        validate(r)
        self.assertEqual(r['b8']['analyses_not_in_run'], ['S7', 'S8', 'S9'])
        self.assertEqual(r['b8']['results_source'], 'rebuilt_from_reports')
        st = {s['id']: s['status'] for s in r['sensitivities']}
        self.assertEqual([k for k, v in st.items() if v == 'not_run'], ['S7', 'S8', 'S9'])
        for aid in ('S7', 'S8', 'S9'):
            s = next(x for x in r['sensitivities'] if x['id'] == aid)
            self.assertTrue(s['reason'].startswith('not in this run'))
            self.assertEqual(r['b8']['supplement'][aid]['status'], 'not_in_run')
        self.assertEqual(r['meta']['scope'], 'REAL')
        self.assertEqual(r['primary']['decision'], 'inconclusive')   # observed on run1 (development data)
        self.assertEqual(r['example_map']['window_start_utc'], '2024-05-11T02:00:00Z')

    def test_final_mode_refuses_incomplete_run(self):
        with self.assertRaisesRegex(adapter.AdapterError, 'results.json is missing'):
            adapter.adapt(RUN1, 'final')

    def test_final_mode_refuses_missing_analysis_even_with_results_json(self):
        root = tmpdir()
        try:
            run = fixture_run(root, clone_missing=False, with_results=True)
            with self.assertRaisesRegex(adapter.AdapterError, "not in this run: \\['S7', 'S8', 'S9'\\]"):
                adapter.adapt(run, 'final')
        finally:
            shutil.rmtree(root)

    def test_results_json_path_used_verbatim_and_tampering_detected(self):
        root = tmpdir()
        try:
            run = fixture_run(root, clone_missing=False, with_results=True)
            r = adapter.adapt(run, 'test')
            self.assertEqual(r['b8']['results_source'], 'results.json')
            self.assertIs(r['b8']['rebuild_equals_results_json'], True)
            res = json.loads((run / 'results.json').read_text())
            self.assertEqual({k: v for k, v in r.items() if k != 'b8'}, res)
            res['by_lead']['30']['brier']['history'] += 1e-6
            (run / 'results.json').write_text(json.dumps(res, indent=1, sort_keys=True))
            r = adapter.adapt(run, 'test')
            self.assertIs(r['b8']['rebuild_equals_results_json'], False)
            self.assertTrue(any('by_lead.30.brier.history' in d for d in r['b8']['rebuild_differences']))
        finally:
            shutil.rmtree(root)

    def test_byte_identical_adapter_output(self):
        a = adapter.dumps(adapter.adapt(RUN1, 'test'))
        b = adapter.dumps(adapter.adapt(RUN1, 'test'))
        self.assertEqual(a, b)


class FinalModePlumbingTest(unittest.TestCase):
    """End-to-end final mode on a complete FIXTURE run (S7-S9 = clones of run1 S6; plumbing only)."""

    def test_final_mode_end_to_end_and_gate(self):
        root = tmpdir()
        try:
            run = fixture_run(root, clone_missing=True, with_results=True)
            r = adapter.adapt(run, 'final')
            self.assertEqual(r['b8']['analyses_not_in_run'], [])
            self.assertIs(r['b8']['rebuild_equals_results_json'], True)
            out, re_ = root / 'out', root / 're'
            for d in (out, re_):
                d.mkdir()
                (d / 'b8_input.json').write_text(adapter.dumps(r))
                build(d / 'b8_input.json', d)
            rep = gate_b8.run_gate(run, out, re_, 'final', root / 'logs/fixture_run.time.log', PROTOCOL)
            errs = {k: v['errors'] for k, v in rep['items'].items() if v['errors']}
            self.assertEqual(errs, {})
            self.assertEqual(rep['overall'], 'PASS')
            md = (out / 'table1_primary_summary.md').read_text()
            self.assertNotIn('TEST BUILD', md)                       # final mode: no banner
            # a finished-run time log is required in final mode
            (root / 'logs/fixture_run.time.log').write_text('run_start_utc 2099-01-01T00:00:00Z\n')
            rep = gate_b8.run_gate(run, out, re_, 'final', root / 'logs/fixture_run.time.log', PROTOCOL)
            self.assertTrue(any('exit 0' in e for e in rep['items']['G2']['errors']))
        finally:
            shutil.rmtree(root)


class GateUnitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tmpdir()
        cls.out = cls.root / 'out'
        cls.out.mkdir()
        (cls.out / 'b8_input.json').write_text(adapter.dumps(adapter.adapt(RUN1, 'test')))
        build(cls.out / 'b8_input.json', cls.out)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root)

    def test_decision_rule(self):
        self.assertEqual(gate_b8.decision([-0.2, -0.1]), 'history_better')
        self.assertEqual(gate_b8.decision([0.1, 0.2]), 'history_worse')
        self.assertEqual(gate_b8.decision([-0.1, 0.1]), 'inconclusive')
        self.assertEqual(gate_b8.decision([-0.1, 0.0]), 'inconclusive')   # zero inside: not "whole interval below"
        self.assertEqual(gate_b8.decision(None), 'undefined')

    def test_pdf_text_extractor_positive_and_negative_control(self):
        self.assertIn('SYNTHETIC', gate_b8.pdf_text(HERE / 'fixtures/SYNTHETIC_fig2_paired_differences.pdf'))
        txt = gate_b8.pdf_text(self.out / 'fig3_example_map_development_data.pdf')
        self.assertIn('DEVELOPMENT DATA', txt)
        self.assertNotIn('SYNTHETIC', txt.upper())

    def test_clean_outputs_have_no_synthetic_label_and_injection_is_caught(self):
        g = gate_b8.Gate()
        gate_b8.scan_synthetic(self.out, g)
        self.assertEqual(g.items['G6']['errors'], [])
        bad = tmpdir()
        try:
            for p in self.out.iterdir():
                shutil.copy(p, bad / p.name)
            p = bad / 'table3_skill_vs_baselines.md'
            p.write_text(p.read_text() + '\nSynthetic\n')
            shutil.copy(HERE / 'fixtures/SYNTHETIC_fig2_paired_differences.pdf', bad / 'fig2_paired_differences.pdf')
            g = gate_b8.Gate()
            gate_b8.scan_synthetic(bad, g)
            errs = ' '.join(g.items['G6']['errors'])
            self.assertIn('table3_skill_vs_baselines.md', errs)
            self.assertIn('fig2_paired_differences.pdf', errs)
        finally:
            shutil.rmtree(bad)

    def test_trace_complete_and_one_changed_digit_fails(self):
        checker, n, _ = verify_trace.verify(self.out / 'b8_input.json', self.out)
        self.assertEqual(checker.errors, [])
        bad = tmpdir()
        try:
            for p in self.out.iterdir():
                shutil.copy(p, bad / p.name)
            p = bad / 'table2_per_lead_brier.csv'
            text = p.read_text()
            i = text.index('0.1', text.index('\n'))
            p.write_text(text[:i] + '0.2' + text[i + 3:])
            checker, _, _ = verify_trace.verify(bad / 'b8_input.json', bad)
            self.assertTrue(checker.errors)
        finally:
            shutil.rmtree(bad)

    def test_every_trace_row_has_an_origin(self):
        import csv
        rows = list(csv.DictReader((self.out / 'number_trace.csv').read_text().splitlines()))
        self.assertTrue(rows)
        self.assertTrue(all(r['origin_file'] for r in rows))
        self.assertEqual({r['origin_file'] for r in rows if r['full_value'] != 'null' and r['origin_file'] == 'not in this run'}, set())


class ScopeGuardTests(unittest.TestCase):
    def test_no_label_reader_data_path_or_network_code(self):
        files = list((HERE / 'b8').glob('*.py')) + list((HERE / 'aur054').glob('*.py')) + [HERE / 'verify_trace.py']
        for p in files:
            text = p.read_text(encoding='utf-8')
            for banned in ('see_aurora', 'import labels', 'from labels', 'Aurora_Data_v3', 'raw/aurorasaurus',
                           'urllib', 'requests', 'import socket', 'http'):
                self.assertNotIn(banned, text, f'{p.name} mentions {banned}')


if __name__ == '__main__':
    unittest.main()
