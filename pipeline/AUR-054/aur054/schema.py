"""Results-object schema derived from runbook Appendix A.4 and section 4 B8.

The planned outputs are fixed here, not in the results file, so a results object
cannot rename, drop or relabel a prespecified sensitivity.
"""
from math import isfinite

from . import SCHEMA_VERSION

LEADS = ('30', '60', '90', '120', '180')
MODELS = ('history', 'latest')
BASELINES = ('climatology', 'geomagnetic')
STAGES = ('planned', 'issued', 'verified', 'scored')
DECISIONS = ('history_better', 'history_worse', 'inconclusive', 'undefined')
SCOPES = ('SYNTHETIC', 'REAL')
CLOUD_POLICIES = ('missing_indicator', 'complete_case')

# Appendix A.4 "Sensitivities (complete list)"; variants split where the protocol lists two.
SENSITIVITY_PLAN = (
    ('S1a', 1, 'GFS availability delay 180 min'),
    ('S1b', 1, 'GFS availability delay 210 min'),
    ('S2', 2, 'Cleaned cohort only'),
    ('S3', 3, 'Reports lasting at most 30 min'),
    ('S4a', 4, 'Mixed cell-windows dropped'),
    ('S4b', 4, 'Mixed cell-windows by majority label (label-blind dedup applied)'),
    ('S5a', 5, '0.5 degree cells'),
    ('S5b', 5, '2 degree cells'),
    ('S6', 6, 'Definitive Kp instead of nowcast Kp'),
    ('S7', 7, 'Complete cases without missing GFS cloud'),
    ('S8', 8, 'Full period 2014-2025, cloud missing where no GFS'),
    ('S9', 9, 'Forward-in-time split (train 2021-2023, calibrate 2024 H1, evaluate 2024-07 to 2025-08-02)'),
)
SENSITIVITY_STATUSES = ('complete', 'undefined', 'not_run')


class SchemaError(ValueError):
    pass


def _fail(path, msg):
    raise SchemaError(f'{path}: {msg}')


def _num(v, path, lo=None, hi=None, nullable=True):
    if v is None:
        if nullable:
            return
        _fail(path, 'required number is null')
    if type(v) not in (int, float) or not isfinite(v):
        _fail(path, f'expected finite number, got {v!r}')
    if lo is not None and v < lo or hi is not None and v > hi:
        _fail(path, f'{v!r} outside [{lo}, {hi}]')


def _int(v, path, nullable=False):
    if v is None and nullable:
        return
    if type(v) is not int or v < 0:
        _fail(path, f'expected non-negative int, got {v!r}')


def _keys(obj, path, required):
    if not isinstance(obj, dict):
        _fail(path, 'expected object')
    missing = [k for k in required if k not in obj]
    if missing:
        _fail(path, f'missing keys {missing}')


def expected_decision(interval):
    if interval is None:
        return 'undefined'
    if interval[1] < 0:
        return 'history_better'
    if interval[0] > 0:
        return 'history_worse'
    return 'inconclusive'


def _interval(v, path):
    if v is None:
        return
    if not isinstance(v, list) or len(v) != 2:
        _fail(path, 'interval must be [lower, upper] or null')
    _num(v[0], path + '[0]', nullable=False)
    _num(v[1], path + '[1]', nullable=False)
    if v[0] > v[1]:
        _fail(path, 'lower > upper')


def _bootstrap(b, path):
    _keys(b, path, ('seed', 'blocks', 'attempted', 'valid', 'invalid'))
    for k in ('seed', 'blocks', 'attempted', 'valid', 'invalid'):
        _int(b[k], f'{path}.{k}')
    if b['valid'] + b['invalid'] != b['attempted']:
        _fail(path, 'valid + invalid != attempted')


def _summary(p, path):
    _keys(p, path, ('estimate', 'interval_95', 'decision', 'missing_leads', 'undefined_reason', 'bootstrap'))
    _num(p['estimate'], path + '.estimate', -1, 1)
    _interval(p['interval_95'], path + '.interval_95')
    _bootstrap(p['bootstrap'], path + '.bootstrap')
    if p['decision'] not in DECISIONS:
        _fail(path + '.decision', f'unknown decision {p["decision"]!r}')
    if p['decision'] != expected_decision(p['interval_95']):
        _fail(path + '.decision', 'decision inconsistent with interval and the A.4 rule')
    if p['estimate'] is None and p['undefined_reason'] is None:
        _fail(path, 'undefined estimate needs undefined_reason')
    if not set(map(str, p['missing_leads'])) <= set(LEADS):
        _fail(path + '.missing_leads', 'unknown lead')


def _count(c, path):
    _keys(c, path, ('n', 'denominator', 'fraction'))
    _int(c['n'], path + '.n')
    _int(c['denominator'], path + '.denominator')
    if c['n'] > c['denominator']:
        _fail(path, 'n > denominator')
    _num(c['fraction'], path + '.fraction', 0, 1)


def _lead(entry, path):
    _keys(entry, path, ('brier', 'counts', 'baseline_skill', 'reliability', 'calibration', 'auc'))
    br = entry['brier']
    _keys(br, path + '.brier', ('history', 'latest', 'delta', 'n'))
    for m in MODELS:
        _num(br[m], f'{path}.brier.{m}', 0, 1)
    _num(br['delta'], path + '.brier.delta', -1, 1)
    _int(br['n'], path + '.brier.n')
    for s in STAGES:
        _count(entry['counts'][s], f'{path}.counts.{s}')
    if entry['counts']['scored']['n'] != br['n']:
        _fail(path, 'counts.scored.n differs from brier.n')
    for b in BASELINES:
        sk = entry['baseline_skill'][b]
        q = f'{path}.baseline_skill.{b}'
        _keys(sk, q, ('n', 'baseline_brier', 'model_brier', 'skill', 'undefined_reason'))
        _int(sk['n'], q + '.n')
        _num(sk['baseline_brier'], q + '.baseline_brier', 0, 1)
        for m in MODELS:
            _num(sk['model_brier'][m], f'{q}.model_brier.{m}', 0, 1)
            _num(sk['skill'][m], f'{q}.skill.{m}')
    for m in MODELS:
        bins = entry['reliability'][m]
        if not isinstance(bins, list) or len(bins) > 10:
            _fail(f'{path}.reliability.{m}', 'expected list of at most 10 bins')
        if bins and sum(b['n'] for b in bins) != br['n']:
            _fail(f'{path}.reliability.{m}', 'bin counts do not sum to scored n')
        for i, b in enumerate(bins):
            q = f'{path}.reliability.{m}[{i}]'
            _keys(b, q, ('bin', 'n', 'positives', 'observed_rate', 'mean_probability'))
            _num(b['observed_rate'], q + '.observed_rate', 0, 1, nullable=False)
            _num(b['mean_probability'], q + '.mean_probability', 0, 1, nullable=False)
        cal = entry['calibration'][m]
        _keys(cal, f'{path}.calibration.{m}', ('intercept', 'slope', 'n', 'positives', 'undefined_reason'))
        _num(cal['intercept'], f'{path}.calibration.{m}.intercept')
        _num(cal['slope'], f'{path}.calibration.{m}.slope')
        auc = entry['auc'][m]
        _keys(auc, f'{path}.auc.{m}', ('value', 'n', 'positives', 'undefined_reason'))
        _num(auc['value'], f'{path}.auc.{m}.value', 0, 1)


def _sensitivity(s, path):
    _keys(s, path, ('id', 'status', 'reason', 'primary', 'scored_rows'))
    if s['status'] not in SENSITIVITY_STATUSES:
        _fail(path + '.status', f'unknown status {s["status"]!r}')
    if s['status'] == 'not_run':
        if not s['reason'] or s['primary'] is not None:
            _fail(path, 'not_run requires a reason and primary=null')
        return
    _summary(s['primary'], path + '.primary')
    _int(s['scored_rows'], path + '.scored_rows')
    undefined = s['primary']['estimate'] is None
    if undefined != (s['status'] == 'undefined'):
        _fail(path, 'status must be "undefined" exactly when the estimate is null')
    if 'dedup_removed_reports' in s:
        _int(s['dedup_removed_reports'], path + '.dedup_removed_reports', nullable=True)


def validate(r):
    """Raise SchemaError on the first violation; return the object unchanged otherwise."""
    _keys(r, '$', ('meta', 'primary', 'by_lead', 'lead_intervals', 'all_five_intersection',
                   'intersection_summary', 'sensitivities', 'example_map'))
    m = r['meta']
    _keys(m, '$.meta', ('schema_version', 'scope', 'primary_cloud_policy', 'development_only',
                        'protocol_sha256', 'single_run_id', 'bootstrap_seed', 'bootstrap_draws'))
    if m['schema_version'] != SCHEMA_VERSION:
        _fail('$.meta.schema_version', f'expected {SCHEMA_VERSION}')
    if m['scope'] not in SCOPES:
        _fail('$.meta.scope', 'scope must be SYNTHETIC or REAL')
    if m['scope'] == 'REAL' and not (m['protocol_sha256'] and m['single_run_id']):
        _fail('$.meta', 'REAL results require the frozen protocol hash and the single-run record id (Gate B8)')
    if m['primary_cloud_policy'] not in CLOUD_POLICIES:
        _fail('$.meta.primary_cloud_policy', 'unknown policy')
    if m['development_only'] is not True:
        _fail('$.meta.development_only', 'the 2021-2025 analysis is development-only by protocol')
    _summary(r['primary'], '$.primary')
    if set(r['by_lead']) != set(LEADS):
        _fail('$.by_lead', f'lead keys must be exactly {LEADS}')
    for lead in LEADS:
        _lead(r['by_lead'][lead], f'$.by_lead.{lead}')
        li = r['lead_intervals'][lead]
        _interval(li['interval_95'], f'$.lead_intervals.{lead}.interval_95')
        _bootstrap(li['bootstrap'], f'$.lead_intervals.{lead}.bootstrap')
    missing = sorted((str(x) for x in r['primary']['missing_leads']), key=int)
    actually_missing = [l for l in LEADS if r['by_lead'][l]['brier']['n'] == 0]
    if missing != actually_missing:
        _fail('$.primary.missing_leads', 'does not match leads with zero scored rows')
    for s in STAGES:
        _count(r['all_five_intersection'][s], f'$.all_five_intersection.{s}')
    if r['intersection_summary'].get('id') != 'I':
        _fail('$.intersection_summary.id', 'must be "I"')
    _sensitivity(r['intersection_summary'], '$.intersection_summary')
    ids = [s.get('id') for s in r['sensitivities']]
    planned = [p[0] for p in SENSITIVITY_PLAN]
    if ids != planned:
        _fail('$.sensitivities', f'ids must be exactly {planned} in order, got {ids}')
    for i, s in enumerate(r['sensitivities']):
        _sensitivity(s, f'$.sensitivities[{i}]')
    for i, s in enumerate(r.get('post_hoc', [])):
        _keys(s, f'$.post_hoc[{i}]', ('id', 'label'))
        if not str(s['id']).startswith('PH'):
            _fail(f'$.post_hoc[{i}].id', 'post hoc analyses must use PH ids')
        _sensitivity(s, f'$.post_hoc[{i}]')
    em = r['example_map']
    _keys(em, '$.example_map', ('date_label', 'lead', 'window_start_utc', 'issue_time_utc', 'cells'))
    if str(em['lead']) not in LEADS:
        _fail('$.example_map.lead', 'unknown lead')
    if not str(em['date_label']).startswith('2024'):
        _fail('$.example_map.date_label', 'runbook B8 asks for a 2024 storm night')
    for i, c in enumerate(em['cells']):
        q = f'$.example_map.cells[{i}]'
        _keys(c, q, ('lat_floor', 'lon_floor', 'cell_deg', 'p_history', 'p_latest'))
        _num(c['p_history'], q + '.p_history', 0, 1)
        _num(c['p_latest'], q + '.p_latest', 0, 1)
        _num(c['lat_floor'], q + '.lat_floor', -90, 89.9, nullable=False)
        _num(c['lon_floor'], q + '.lon_floor', -180, 180, nullable=False)
        if c.get('outcome') not in (None, 0, 1):
            _fail(q + '.outcome', 'outcome must be 0, 1 or null')
    return r


def sensitivity_label(sid, policy):
    """Label from the plan; S7 flips meaning if the cloud amendment made complete-case primary."""
    label = {p[0]: p[2] for p in SENSITIVITY_PLAN}[sid]
    if sid == 'S7' and policy == 'complete_case':
        label = 'Missing-indicator cloud (primary is complete-case under the pre-freeze amendment)'
    return label
