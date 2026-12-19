"""Unit tests for AUR-054 (synthetic, hand-built results only; no research data or labels)."""
import copy
import csv
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from aur054 import fmt, schema
from aur054.build import build
from aur054.tables import table1_primary, table2_per_lead, table4_counts, table6_sensitivities, to_csv, to_md, to_tex
import verify_trace

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / 'fixtures' / 'SYNTHETIC_results.json'
SCRATCH = HERE / '.build' / 'tmp'


def summary(est, iv, blocks=2):
    return {'estimate': est, 'interval_95': iv, 'decision': schema.expected_decision(iv), 'missing_leads': [],
            'undefined_reason': None if est is not None else 'lead_without_scored_pairs',
            'bootstrap': {'seed': 20261206, 'blocks': blocks, 'attempted': 10000, 'valid': 10000, 'invalid': 0}}


def count(n, d):
    return {'n': n, 'denominator': d, 'fraction': n / d if d else None}


def hand_results():
    """Hand-computed planted case: at every lead 2 scored rows, history misses by 0.25, latest by 0.5."""
    lead = {
        'brier': {'history': 0.0625, 'latest': 0.25, 'delta': -0.1875, 'n': 2},
        'counts': {'planned': count(4, 4), 'issued': count(3, 4), 'verified': count(3, 4), 'scored': count(2, 4)},
        'baseline_skill': {b: {'n': 2, 'baseline_brier': 0.25, 'model_brier': {'history': 0.0625, 'latest': 0.25},
                               'skill': {'history': 0.75, 'latest': 0.0}, 'undefined_reason': None}
                           for b in schema.BASELINES},
        'reliability': {m: [{'bin': 1, 'n': 1, 'positives': 0, 'denominator': 2, 'observed_rate': 0.0,
                             'mean_probability': 0.25 if m == 'history' else 0.5},
                            {'bin': 2, 'n': 1, 'positives': 1, 'denominator': 2, 'observed_rate': 1.0,
                             'mean_probability': 0.75 if m == 'history' else 0.5}] for m in schema.MODELS},
        'calibration': {m: {'intercept': None, 'slope': None, 'n': 2, 'positives': 1, 'clipped': 0,
                            'undefined_reason': 'separation' if m == 'history' else 'constant_probability'}
                        for m in schema.MODELS},
        'auc': {m: {'value': 1.0 if m == 'history' else 0.5, 'n': 2, 'positives': 1, 'pair_denominator': 1,
                    'undefined_reason': None} for m in schema.MODELS}}
    sens = []
    for sid, _, _ in schema.SENSITIVITY_PLAN:
        sens.append({'id': sid, 'status': 'complete', 'reason': None, 'scored_rows': 10,
                     'primary': summary(-0.1875, [-0.1875, -0.1875])})
    return {
        'meta': {'schema_version': 'aur054-results/1', 'scope': 'SYNTHETIC', 'development_only': True,
                 'primary_cloud_policy': 'missing_indicator', 'protocol_sha256': None, 'single_run_id': None,
                 'bootstrap_seed': 20261206, 'bootstrap_draws': 10000},
        'primary': summary(-0.1875, [-0.1875, -0.1875]),
        'by_lead': {l: copy.deepcopy(lead) for l in schema.LEADS},
        'lead_intervals': {l: {'interval_95': [-0.1875, -0.1875],
                               'bootstrap': {'seed': 20261206, 'blocks': 2, 'attempted': 10000, 'valid': 10000,
                                             'invalid': 0}} for l in schema.LEADS},
        'all_five_intersection': {s: count(2, 4) for s in schema.STAGES},
        'intersection_summary': {'id': 'I', 'status': 'complete', 'reason': None, 'scored_rows': 10,
                                 'primary': summary(-0.1875, [-0.1875, -0.1875])},
        'sensitivities': sens,
        'example_map': {'date_label': '2024-01-01 SYNTHETIC', 'lead': 60, 'window_start_utc': 'x',
                        'issue_time_utc': 'y', 'cells': [{'lat_floor': 60, 'lon_floor': -100, 'cell_deg': 1.0,
                                                          'p_history': 0.5, 'p_latest': 0.25, 'outcome': 1}]}}


def tmpdir():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(dir=SCRATCH))


class FormatTests(unittest.TestCase):
    def test_rounding_half_even_on_exact_binary_value(self):
        self.assertEqual(fmt.fmt(0.0625, 'calib'), '0.06')    # exact tie -> even
        self.assertEqual(fmt.fmt(0.375, 'calib'), '0.38')     # exact tie -> even
        self.assertEqual(fmt.fmt(0.125, 'skill'), '0.125')
        self.assertEqual(fmt.fmt(0.5, 'pct'), '50.0')
        self.assertEqual(fmt.fmt(2 / 3, 'pct'), '66.7')
        self.assertEqual(fmt.fmt(-0.1875, 'delta'), '-0.18750')
        self.assertEqual(fmt.fmt(-1e-9, 'delta'), '0.00000')  # no negative zero
        self.assertEqual(fmt.fmt(None, 'brier'), 'NA')
        self.assertEqual(fmt.fmt(82715, 'count'), '82715')
        with self.assertRaises(TypeError):
            fmt.fmt(1.0, 'count')

    def test_independent_rounding_agrees_on_grid(self):
        for i in range(-20001, 20002, 7):
            v = i / 13337.0
            for kind, rule in (('delta', '5 dp, half-even'), ('brier', '4 dp, half-even'),
                               ('pct', 'x100, 1 dp, half-even'), ('calib', '2 dp, half-even')):
                self.assertEqual(fmt.fmt(v, kind), verify_trace.display(v, rule), (v, kind))

    def test_tex_minus_and_escapes(self):
        self.assertEqual(fmt.tex('-0.18750'), '$-$0.18750')
        self.assertEqual(fmt.tex('95% lower_x & #'), r'95\% lower\_x \& \#')


class SchemaTests(unittest.TestCase):
    def test_hand_results_valid(self):
        schema.validate(hand_results())

    def test_rejections(self):
        cases = {
            'missing sensitivity': lambda r: r['sensitivities'].pop(3),
            'reordered sensitivity': lambda r: r['sensitivities'].reverse(),
            'decision inconsistent': lambda r: r['primary'].update(decision='history_worse'),
            'real without freeze': lambda r: r['meta'].update(scope='REAL'),
            'not development-only': lambda r: r['meta'].update(development_only=False),
            'lead missing': lambda r: r['by_lead'].pop('90'),
            'probability out of range': lambda r: r['by_lead']['30']['brier'].update(history=1.5),
            'scored count mismatch': lambda r: r['by_lead']['30']['counts']['scored'].update(n=1),
            'missing_leads mismatch': lambda r: r['primary'].update(missing_leads=['30']),
            'bad post hoc id': lambda r: r.update(post_hoc=[dict(r['sensitivities'][0], id='S10', label='x')]),
            'not_run with numbers': lambda r: r['sensitivities'][0].update(status='not_run', reason='x'),
            'map not 2024': lambda r: r['example_map'].update(date_label='2023-01-01'),
            'intersection missing id': lambda r: r['intersection_summary'].update(id='X'),
            'bootstrap arithmetic': lambda r: r['primary']['bootstrap'].update(invalid=3),
        }
        for name, mutate in cases.items():
            r = hand_results()
            mutate(r)
            with self.subTest(name), self.assertRaises(schema.SchemaError):
                schema.validate(r)

    def test_real_scope_accepted_only_with_freeze_record(self):
        r = hand_results()
        r['meta'].update(scope='REAL', protocol_sha256='a' * 64, single_run_id='run-1')
        schema.validate(r)


class TableTests(unittest.TestCase):
    def test_hand_values_rendered_exactly(self):
        r = hand_results()
        rows = list(csv.reader(to_csv(table2_per_lead(r)).splitlines()))
        self.assertEqual(rows[1], ['30', '2', '0.0625', '0.2500', '-0.18750', '-0.18750', '-0.18750'])
        rows = list(csv.reader(to_csv(table4_counts(r)).splitlines()))
        self.assertEqual(rows[1], ['30', '4', '3', '75.0', '3', '75.0', '2', '50.0'])
        self.assertEqual(rows[-1][0], 'All five (intersection)')
        rows = list(csv.reader(to_csv(table1_primary(r)).splitlines()))
        self.assertEqual(rows[1][1:5], ['-0.18750', '-0.18750', '-0.18750', 'history better'])
        self.assertTrue(rows[2][0].startswith('Secondary: same estimand'))

    def test_undefined_primary_and_not_run_sensitivity(self):
        r = hand_results()
        r['by_lead']['180']['brier'].update(history=None, latest=None, delta=None, n=0)
        r['by_lead']['180']['counts']['scored'] = count(0, 4)
        for m in schema.MODELS:
            r['by_lead']['180']['reliability'][m] = []
        r['primary'] = summary(None, None)
        r['primary']['missing_leads'] = [180]
        r['sensitivities'][8] = {'id': 'S6', 'status': 'not_run', 'reason': 'no definitive Kp', 'primary': None,
                                 'scored_rows': None}
        schema.validate(r)
        t = table6_sensitivities(r)
        rows = list(csv.reader(to_csv(t).splitlines()))
        self.assertEqual(rows[1][3:8], ['undefined', 'NA', 'NA', 'NA', 'undefined'])
        self.assertEqual(rows[1][-1], 'lead_without_scored_pairs')
        s6 = next(x for x in rows if x[0] == 'S6')
        self.assertEqual(s6[3:9], ['not_run', 'NA', 'NA', 'NA', 'not run', 'NA'])
        self.assertEqual(s6[-1], 'no definitive Kp')

    def test_complete_case_amendment_relabels_s7(self):
        r = hand_results()
        r['meta']['primary_cloud_policy'] = 'complete_case'
        rows = list(csv.reader(to_csv(table6_sensitivities(r)).splitlines()))
        self.assertIn('complete-case', rows[1][1])
        self.assertTrue(next(x for x in rows if x[0] == 'S7')[1].startswith('Missing-indicator cloud'))

    def test_three_formats_carry_same_cells(self):
        t = table2_per_lead(hand_results())
        md = verify_trace.md_rows(to_md(t, 'SYNTHETIC banner'))
        tex = verify_trace.tex_rows(to_tex(t, 'SYNTHETIC banner'))
        csv_rows = list(csv.reader(to_csv(t).splitlines()))[1:]
        self.assertEqual(md, csv_rows)
        self.assertEqual(tex, csv_rows)


class BuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.b = tmpdir(), tmpdir()
        cls.manifest = build(FIXTURE, cls.a)
        build(FIXTURE, cls.b)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.a)
        shutil.rmtree(cls.b)

    def test_every_planned_output_present_and_labelled(self):
        names = set(self.manifest['outputs'])
        for stem in ('table1_primary_summary', 'table2_per_lead_brier', 'table3_skill_vs_baselines',
                     'table4_counts_per_lead', 'table5_calibration_auc', 'table6_sensitivities',
                     'tableS1_reliability_bins'):
            for ext in ('csv', 'md', 'tex'):
                self.assertIn(f'SYNTHETIC_{stem}.{ext}', names)
        for stem in ('fig1_reliability', 'fig2_paired_differences', 'fig3_example_map_development_data',
                     'figS1_sensitivity_forest'):
            for ext in ('pdf', 'png'):
                self.assertIn(f'SYNTHETIC_{stem}.{ext}', names)
        self.assertIn('SYNTHETIC_number_trace.csv', names)
        self.assertTrue(all(p.name.startswith('SYNTHETIC_') for p in self.a.iterdir()))

    def test_markdown_and_tex_carry_synthetic_banner(self):
        for p in list(self.a.glob('*.md')) + list(self.a.glob('*.tex')):
            self.assertIn('SYNTHETIC FIXTURE', p.read_text(encoding='utf-8'), p.name)

    def test_figures_watermarked_and_600_dpi(self):
        for pdf in self.a.glob('*.pdf'):
            self.assertIn(b'SYNTHETIC AUR-054 output', pdf.read_bytes())
            self.assertEqual(verify_trace.png_dpi(pdf.with_suffix('.png')), 600)

    def test_independent_trace_verification_passes(self):
        checker, n, _ = verify_trace.verify(FIXTURE, self.a)
        self.assertEqual(checker.errors, [])
        self.assertEqual(n, self.manifest['trace_rows'])

    def test_byte_identical_rebuild(self):
        for name in self.manifest['outputs']:
            self.assertEqual((self.a / name).read_bytes(), (self.b / name).read_bytes(), name)

    def test_tampering_is_detected(self):
        bad = tmpdir()
        try:
            for p in self.a.iterdir():
                shutil.copy(p, bad / p.name)
            path = bad / 'SYNTHETIC_table2_per_lead_brier.csv'
            path.write_text(path.read_text().replace('-0.0', '-0.9', 1))
            checker, _, _ = verify_trace.verify(FIXTURE, bad)
            self.assertTrue(checker.errors)
            other = bad / 'results_copy.json'
            data = json.loads(FIXTURE.read_text())
            data['by_lead']['30']['brier']['history'] += 0.001
            other.write_text(json.dumps(data))
            checker, _, _ = verify_trace.verify(other, bad)
            self.assertTrue(any('hash mismatch' in e for e in checker.errors))
        finally:
            shutil.rmtree(bad)


class UndefinedBuildTests(unittest.TestCase):
    def test_undefined_primary_builds_and_traces(self):
        r = hand_results()
        r['by_lead']['180']['brier'].update(history=None, latest=None, delta=None, n=0)
        r['by_lead']['180']['counts']['scored'] = count(0, 4)
        for m in schema.MODELS:
            r['by_lead']['180']['reliability'][m] = []
        r['lead_intervals']['180']['interval_95'] = None
        r['primary'] = summary(None, None)
        r['primary']['missing_leads'] = [180]
        out = tmpdir()
        try:
            path = out / 'SYNTHETIC_hand_results.json'
            path.write_text(json.dumps(r))
            build(path, out / 'o')
            checker, n, _ = verify_trace.verify(path, out / 'o')
            self.assertEqual(checker.errors, [])
            t1 = list(csv.reader((out / 'o' / 'SYNTHETIC_table1_primary_summary.csv').read_text().splitlines()))
            self.assertEqual(t1[1][1:5], ['NA', 'NA', 'NA', 'undefined'])
        finally:
            shutil.rmtree(out)


class ScopeGuardTests(unittest.TestCase):
    def test_no_label_or_data_access_in_code(self):
        for p in list((HERE / 'aur054').glob('*.py')) + [HERE / 'fixtures' / 'make_synthetic.py']:
            text = p.read_text(encoding='utf-8')
            for banned in ('see_aurora', 'import labels', 'from labels', 'Aurora_Data_v3', 'raw/aurorasaurus',
                           'urllib', 'requests', 'socket'):
                self.assertNotIn(banned, text, f'{p.name} mentions {banned}')

    def test_fixture_is_synthetic(self):
        r = json.loads(FIXTURE.read_text())
        self.assertEqual(r['meta']['scope'], 'SYNTHETIC')
        self.assertIsNone(r['meta']['protocol_sha256'])
        self.assertTrue(FIXTURE.name.startswith('SYNTHETIC_'))


if __name__ == '__main__':
    unittest.main()
