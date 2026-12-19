"""AUR-053 unit tests, model + evaluation side (AUR-050 venv: scikit-learn 1.8.0). Synthetic fixtures
only: the AUR-050 fixture generator (pinned aur050.py) and the AUR-051 evaluator test-suite (pinned).
Run: sh sbx.sh /Users/leo/Aurora_Prepublication/AUR-050/.venv/bin/python -B -m unittest -v test_aur053_models
"""
import json
import sys
import tempfile
import unittest
from datetime import UTC, timedelta
from pathlib import Path

import numpy as np

import common as c
import evaluate as E
import model_stage as M

HIST = ['kp_previous_1', 'kp_previous_2', 'kp_change', 'bz_mean_30', 'bz_min_30', 'southward_bz_30', 'speed_mean_30',
        'density_mean_30', 'pressure_mean_30', 'bz_mean_60', 'bz_min_60', 'southward_bz_60', 'speed_mean_60',
        'density_mean_60', 'pressure_mean_60', 'bz_mean_180', 'bz_min_180', 'southward_bz_180', 'speed_mean_180',
        'density_mean_180', 'pressure_mean_180', 'newell_mean_60', 'ae_max_60', 'sym_h_min_60', 'newell_mean_180',
        'ae_max_180', 'sym_h_min_180']
c.PINS[c.PRE / 'AUR-050/aur050.py'] = 'b046b9624fb2b2205f28df7f17a6c56f785f259db55e92f5168bf1c1c6885660'
c.PINS[c.PRE / 'AUR-051/run_fixture.py'] = '24aed10fbfc9f28af878ebb766acb9070ad88de80b02030ba9f7d439e6eda4f9'
c.PINS[c.PRE / 'AUR-051/test_evaluate_fixture.py'] = '17e0a9a59944228ed15842ca0612f309cacc9c11ef7bd0faf328b5100c91ecba'
aur050 = c.load_pinned_module(c.PRE / 'AUR-050/aur050.py', 'aur050')
TMP = Path(tempfile.mkdtemp(dir=c.HERE / 'tmp'))


def fixture_npz(path, split_mode='rotation', y_override=None):
    """AUR-050 synthetic fixture (720 cell-windows, 15 blocks, 2022-2024) mapped onto the AUR-053 layout."""
    d = aur050.fixture()
    n = len(d.y)
    keys = [(t, i % 60, 0) for i, t in enumerate(d.times)]
    bow, fob, _ = c.blocks_and_folds(keys)
    lead, lv, hv, blk, fold, fwd, y, we, ci = [], [], [], [], [], [], [], [], []
    for L_ in c.LEADS:
        x = d.features[L_]
        for k in range(n):
            latest = np.full(15, np.nan)
            latest[M.LATEST.index('aacgm_mlat')] = x[k, 0]
            latest[M.LATEST.index('kp')] = x[k, 1]
            latest[M.LATEST.index('bz')] = x[k, 2]
            latest[M.LATEST.index('cloud_left')] = latest[M.LATEST.index('cloud_right')] = x[k, 3]
            latest[M.LATEST.index('solar_elevation')] = -20.0
            hist = np.full(27, np.nan)
            hist[HIST.index('bz_mean_30')], hist[HIST.index('bz_min_60')] = x[k, 4], x[k, 5]
            hist[HIST.index('southward_bz_180')], hist[HIST.index('kp_previous_1')] = x[k, 6], x[k, 7]
            lead.append(L_), lv.append(latest), hv.append(hist)
            b = bow[d.times[k]]
            blk.append(b), fold.append(fob[b]), we.append(int(d.times[k].timestamp())), ci.append(k % 60)
            fwd.append(c.forward_role(d.times[k]) if split_mode == 'forward' else -1)
            y.append(int(d.y[k]))
    y = np.array(y, dtype=np.int8)
    if y_override is not None:
        y = y_override(y, np.array(fold), np.array(fwd), np.array(lead))
    np.savez_compressed(path, lead=np.array(lead, dtype=np.int16), window_epoch=np.array(we), cell_i=np.array(ci, dtype=np.int32),
                        cell_j=np.zeros(len(ci), dtype=np.int32), cell_deg=np.array(1.0), block=np.array(blk, dtype=np.int32),
                        fold=np.array(fold, dtype=np.int8), forward_role=np.array(fwd, dtype=np.int8), y=y,
                        latest_vals=np.array(lv), hist_vals=np.array(hv), latest_names=np.array(M.LATEST),
                        hist_names=np.array(HIST), split_mode=np.array(split_mode), analysis=np.array('fixture'))
    return path


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = fixture_npz(TMP / 'base.npz')

    def test_configs_identical_to_aur050_draw(self):
        self.assertEqual(M.CONFIGS, aur050.CONFIGS)
        self.assertEqual(len(M.CONFIGS), 30)

    def test_p1_group_indicators(self):
        d = np.load(self.base)
        lat, ln = M.design(d['latest_vals'], d['hist_vals'], HIST, 'latest')
        his, hn = M.design(d['latest_vals'], d['hist_vals'], HIST, 'history')
        self.assertEqual(lat.shape[1], 15 + 5)
        self.assertEqual(his.shape[1], 15 + 27 + 6)
        self.assertEqual(ln[15:], ['ind_kp', 'ind_omni_solar_wind_latest', 'ind_omni_ae_symh_latest', 'ind_gfs_cloud', 'ind_geometry'])
        self.assertEqual(hn[-1], 'ind_omni_history')
        np.testing.assert_array_equal(lat[:, :15], his[:, :15])
        # kp group: latest-only uses kp only; history adds the Kp history (kp_previous_2 / kp_change are NaN here)
        kp_nan = np.isnan(d['latest_vals'][:, M.LATEST.index('kp')])
        np.testing.assert_array_equal(lat[:, 15], kp_nan.astype(float))
        self.assertTrue((his[:, 15 + 27] == 1).all())
        self.assertTrue((lat[:, 16] == 1).all())          # solar-wind group has missing members -> 1
        gcols = [M.LATEST.index(n) for n in M.GROUPS_SHARED['geometry']]
        geo = np.isnan(d['latest_vals'][:, gcols]).any(axis=1)
        np.testing.assert_array_equal(lat[:, 19], geo.astype(float))   # geometry group = ANY member missing

    def test_label_perturbations(self):
        ref = M.job(str(self.base), '1', 30, 'history')

        def flip_eval(y, fold, fwd, lead):
            y = y.copy()
            y[fold == 1] = 1 - y[fold == 1]
            return y

        def flip_cal(y, fold, fwd, lead):
            y = y.copy()
            m = (fold == 2) & (np.arange(len(y)) % 3 == 0)
            y[m] = 1 - y[m]
            return y
        ev_ = M.job(str(fixture_npz(TMP / 'ev.npz', y_override=flip_eval)), '1', 30, 'history')
        for k in ('losses', 'selected_config', 'p_raw', 'p_cal', 'calibration', 'eval_index'):
            self.assertEqual(ref[k], ev_[k], k)
        ca = M.job(str(fixture_npz(TMP / 'ca.npz', y_override=flip_cal)), '1', 30, 'history')
        for k in ('losses', 'selected_config', 'p_raw'):
            self.assertEqual(ref[k], ca[k], k)
        self.assertNotEqual(ref['calibration']['parameters'], ca['calibration']['parameters'])
        self.assertEqual(len(ref['losses']), 30)
        self.assertTrue(all(len(x) == 3 for x in ref['losses']))

    def test_calibration_threshold_and_single_class(self):
        from sklearn.ensemble import HistGradientBoostingClassifier
        rng = np.random.default_rng(1)
        x = rng.normal(size=(400, 2))
        yy = (x[:, 0] > 0).astype(int)
        m = HistGradientBoostingClassifier(max_iter=5).fit(x, yy)
        for n1, want in ((100, 'isotonic'), (99, 'platt')):
            idx = np.r_[np.flatnonzero(yy == 0)[:100], np.flatnonzero(yy == 1)[:n1]]
            self.assertEqual(M.calibrate(m, x[idx], yy[idx])[1]['method'], want)
        cal, audit = M.calibrate(m, x[yy == 0][:50], yy[yy == 0][:50])
        self.assertIsNone(cal)
        self.assertEqual(audit['failure'], 'single_class_calibration_set')

    def test_geomagnetic_baseline_complete_rows_only(self):
        r = M.job(str(self.base), '2', 60, 'latest')
        d = np.load(self.base)
        ev = r['eval_index']
        dm_ok = ~(np.isnan(d['latest_vals'][ev, M.LATEST.index('aacgm_mlat')]) | np.isnan(d['latest_vals'][ev, M.LATEST.index('kp')]))
        got = np.array([p is not None for p in r['baseline']['p_geomagnetic']])
        np.testing.assert_array_equal(got, dm_ok)
        self.assertTrue(0 < r['baseline']['climatology'] < 1)


class EndToEnd(unittest.TestCase):
    def test_rotation_and_forward_through_evaluator_and_aur054_schema(self):
        import run_all as R
        reps = {}
        for mode in ('rotation', 'forward'):
            npz = fixture_npz(TMP / f'e2e_{mode}.npz', split_mode=mode)
            out = TMP / f'e2e_{mode}'
            M.run(npz, out, workers=4)
            d = dict(np.load(npz))
            pred = dict(np.load(out / 'predictions.npz'))
            audit = json.loads((out / 'model_audit.json').read_text())
            n_jobs = 50 if mode == 'rotation' else 10
            self.assertEqual(len(audit['jobs']), n_jobs)
            rows, idx = R.rows_for_eval(d, pred, mode)
            if mode == 'rotation':
                self.assertEqual(len(rows), len(d['y']))
                self.assertFalse(np.isnan(pred['p_history']).any() or np.isnan(pred['p_latest']).any())
            else:
                self.assertEqual(len(rows), int((d['forward_role'] == 2).sum()))
            rep = R.jsonable(E.evaluate(rows))
            self.assertEqual(sorted(rep['by_lead']), sorted(map(str, c.LEADS)))
            for L_ in rep['by_lead'].values():
                b = L_['brier']
                self.assertAlmostEqual(b['delta'], b['history'] - b['latest'], places=12)
            reps[mode] = rep
            R.write_predictions(TMP / f'{mode}.csv.gz', 'fixture', d, pred, 'run', 'now')
        reps['primary'] = reps['rotation']
        reps['I'] = R.jsonable(E.evaluate(E.intersection_rows(R.rows_for_eval(dict(np.load(TMP / 'e2e_rotation.npz')),
                                                                               dict(np.load(TMP / 'e2e_rotation/predictions.npz')), 'rotation')[0])))
        sens = [R.sens_entry(a[0], reps['forward'] if a[0] == 'S9' else reps['rotation']) for a in R.A.ANALYSES[1:]]
        d = dict(np.load(TMP / 'e2e_rotation.npz'))
        # example map needs a 2024 window: the fixture has 2024 blocks
        ex = R.example_map(d, dict(np.load(TMP / 'e2e_rotation/predictions.npz')))
        res = R.build_results(reps, sens, ex, 'fixture-run')
        res['meta']['scope'] = 'SYNTHETIC'
        sys.path.insert(0, str(c.PRE / 'AUR-054'))
        from aur054.schema import validate
        validate(json.loads(json.dumps(res)))


class AUR051SuiteThroughWrapper(unittest.TestCase):
    def test_all_aur051_tests_pass_against_the_real_data_wrapper(self):
        E.CASE_NS = E.BLOCK_NS = 'fixture:'
        try:
            sys.modules['evaluate_fixture'] = E.ev
            c.load_pinned_module(c.PRE / 'AUR-051/run_fixture.py', 'run_fixture')
            mod = c.load_pinned_module(c.PRE / 'AUR-051/test_evaluate_fixture.py', 'aur051_tests')
            self.assertIs(mod.ev._validated, E._validated_real)
            suite = unittest.defaultTestLoader.loadTestsFromModule(mod)
            res = unittest.TextTestRunner(stream=open('/dev/null', 'w'), verbosity=0).run(suite)
            detail = [(str(t), tb[-600:]) for t, tb in res.failures + res.errors]
            self.assertEqual((res.testsRun, len(res.failures), len(res.errors)), (19, 0, 0), detail)
        finally:
            E.CASE_NS, E.BLOCK_NS = 'cw:', 'blk:'


if __name__ == '__main__':
    unittest.main()
