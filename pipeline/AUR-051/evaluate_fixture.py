"""Independent, offline AUR-051 evaluator. Accepts in-memory invented fixtures only."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import exp, fsum, isfinite, log, log1p
from random import Random

LEADS = (30, 60, 90, 120, 180)
BOOTSTRAP_SEED = 20261206
BOOTSTRAP_DRAWS = 10_000
MODELS = ('history', 'latest')
CAL_EPS = 1e-6


@dataclass(frozen=True, slots=True)
class FixtureRow:
    """One planned case/lead; None means unresolved or no issued probability."""

    case_id: str
    lead: int
    block_id: str
    toy_outcome: int | None
    history: float | None
    latest: float | None
    climatology: float | None = None
    geomagnetic: float | None = None


def _validated(rows):
    seen, blocks, outcomes = set(), {}, {}
    rows = tuple(rows)
    for r in rows:
        if type(r) is not FixtureRow:
            raise ValueError('expected FixtureRow, not an external table or mapping')
        for key in (r.case_id, r.block_id):
            if type(key) is not str or not key.startswith('fixture:') or not key[8:].strip():
                raise ValueError('IDs must use the nonempty fixture: namespace')
        if type(r.lead) is not int or r.lead not in LEADS:
            raise ValueError('unsupported lead')
        key = (r.case_id, r.lead)
        if key in seen:
            raise ValueError('duplicate case/lead')
        seen.add(key)
        if blocks.setdefault(r.case_id, r.block_id) != r.block_id:
            raise ValueError('case assigned to conflicting blocks')
        y = r.toy_outcome
        if y is not None:
            if type(y) is not int or y not in (0, 1):
                raise ValueError('toy_outcome must be 0, 1, or None')
            if outcomes.setdefault(r.case_id, y) != y:
                raise ValueError('conflicting toy outcomes for a case')
        for p in (r.history, r.latest, r.climatology, r.geomagnetic):
            if p is not None and (type(p) not in (int, float) or not 0 <= p <= 1):
                raise ValueError('probabilities must be finite numbers in [0, 1] or None')
    return sorted(rows, key=lambda r: (r.lead, r.case_id))


def _issued(r):
    return r.history is not None and r.latest is not None


def _scored(r):
    return _issued(r) and r.toy_outcome is not None


def _mean(xs):
    xs = tuple(xs)
    return fsum(xs) / len(xs) if xs else None


def _loss(r, model):
    return (getattr(r, model) - r.toy_outcome) ** 2


def _delta(r):
    return _loss(r, 'history') - _loss(r, 'latest')


def _bootstrap_draws(rows):
    """Compress each block to paired loss sums and row counts by lead."""
    grouped = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if _scored(r):
            grouped[r.block_id][r.lead].append(_delta(r))
    ids = sorted(grouped)
    blocks = [{lead: (fsum(ds), len(ds)) for lead, ds in grouped[key].items()}
              for key in ids]
    n = len(blocks)
    rng = Random(BOOTSTRAP_SEED)
    draws = {'blocks': n, 'attempted': BOOTSTRAP_DRAWS if n else 0,
             'summary': [], 'leads': {lead: [] for lead in LEADS}}
    for _ in range(draws['attempted']):
        # One sample of block indices reused at ALL leads in this replicate.
        multiplicities = sorted(Counter(rng.randrange(n) for _ in ids).items())
        sums, counts = defaultdict(list), Counter()
        for index, m in multiplicities:
            for lead, (loss_sum, count) in blocks[index].items():
                sums[lead].append(m * loss_sum)
                counts[lead] += m * count
        means = {lead: fsum(sums[lead]) / counts[lead] for lead in LEADS if counts[lead]}
        for lead, value in means.items():
            draws['leads'][lead].append(value)
        if len(means) == len(LEADS):
            draws['summary'].append(_mean(means.values()))
    return draws


def _interval(values):
    if not values:
        return None
    ordered = sorted(values)

    def quantile(q):
        i = (len(ordered) - 1) * q
        lo = int(i)
        return ordered[lo] + (i - lo) * (ordered[min(lo + 1, len(ordered) - 1)] - ordered[lo])

    return [quantile(.025), quantile(.975)]


def _decision(interval):
    if interval is None:
        return 'undefined'
    if interval[1] < 0:
        return 'history_better'
    if interval[0] > 0:
        return 'history_worse'
    return 'inconclusive'


def _uncertainty(values, draws):
    return {'interval_95': _interval(values),
            'bootstrap': {'seed': BOOTSTRAP_SEED, 'blocks': draws['blocks'],
                          'attempted': draws['attempted'], 'valid': len(values),
                          'invalid': draws['attempted'] - len(values)}}


def _count(n, d):
    return {'n': n, 'denominator': d, 'fraction': n / d if d else None}


def _counts_and_intersection(rows):
    stages = {'planned': lambda r: True, 'issued': _issued,
              'verified': lambda r: r.toy_outcome is not None, 'scored': _scored}
    by_stage = {stage: {lead: set() for lead in LEADS} for stage in stages}
    for r in rows:
        for stage, predicate in stages.items():
            if predicate(r):
                by_stage[stage][r.lead].add(r.case_id)
    by_lead = {lead: {stage: _count(len(keys[lead]), len(by_stage['planned'][lead]))
                      for stage, keys in by_stage.items()} for lead in LEADS}
    union_n = len(set.union(*by_stage['planned'].values()))
    intersection = {stage: _count(len(set.intersection(*keys.values())), union_n)
                    for stage, keys in by_stage.items()}
    return by_lead, intersection


def _skill(scored, baseline):
    matched = [r for r in scored if getattr(r, baseline) is not None]
    base_brier = _mean(_loss(r, baseline) for r in matched)
    model_brier = {m: _mean(_loss(r, m) for r in matched) for m in MODELS}
    reason = None if base_brier else ('zero_baseline_brier' if matched else 'no_matched_baseline_rows')
    skill = {}
    for m, value in model_brier.items():
        ratio = 1 - value / base_brier if base_brier and value is not None else None
        if ratio is not None and not isfinite(ratio):
            reason, ratio = 'nonfinite_skill', None
        skill[m] = ratio
    return {'n': len(matched), 'baseline_brier': base_brier, 'model_brier': model_brier,
            'skill': skill, 'undefined_reason': reason}


def _reliability(scored, model):
    ordered = sorted(scored, key=lambda r: (getattr(r, model), r.case_id))
    n = len(ordered)
    k = min(10, n)
    if not k:
        return []
    size, extra = divmod(n, k)
    bins, start = [], 0
    for i in range(k):
        count = size + int(i < extra)
        group = ordered[start:start + count]
        start += count
        positives = sum(r.toy_outcome for r in group)
        probs = [getattr(r, model) for r in group]
        bins.append({'bin': i + 1, 'n': count, 'positives': positives, 'denominator': n,
                     'observed_rate': positives / count, 'mean_probability': _mean(probs),
                     'min_probability': probs[0], 'max_probability': probs[-1]})
    return bins


def _outcome_groups(scored, model, transform):
    counts = defaultdict(lambda: [0, 0])
    for r in scored:
        counts[transform(getattr(r, model))][r.toy_outcome] += 1
    return sorted(counts.items())


def _auc(scored, model):
    pos = sum(r.toy_outcome for r in scored)
    pairs = pos * (len(scored) - pos)
    preceding_neg = doubled_credit = 0
    for _, (neg, positives) in _outcome_groups(scored, model, lambda p: p):
        doubled_credit += positives * (2 * preceding_neg + neg)
        preceding_neg += neg
    return {'value': doubled_credit / (2 * pairs) if pairs else None,
            'n': len(scored), 'positives': pos, 'pair_denominator': pairs,
            'undefined_reason': None if pairs else 'no_matched_rows' if not scored else 'single_class'}


def _logit(p):
    p = max(CAL_EPS, min(1 - CAL_EPS, p))
    return log(p) - log1p(-p)


def _softplus(t):
    return max(t, 0) + log1p(exp(-abs(t)))


def _logistic_fit(groups, pos, n):
    # Scale the covariate to [-1, 1] before solving the two score equations.
    lo, hi = groups[0][0], groups[-1][0]
    scale = (hi - lo) / 2
    center = lo + scale
    scaled = [((x - center) / scale, neg, plus) for x, (neg, plus) in groups]

    def loss(a, b):
        return fsum(neg * _softplus(a + b*x) + plus * _softplus(-a - b*x)
                    for x, neg, plus in scaled)

    a, b = log(pos / (n - pos)), 0.0
    for _ in range(100):
        ga, gb, haa, hab, hbb = [], [], [], [], []
        for x, neg, plus in scaled:
            z = a + b*x
            w = exp(-abs(z))
            high, low = 1 / (1 + w), w / (1 + w)
            p, q = (high, low) if z >= 0 else (low, high)
            residual, weight = plus*q - neg*p, (neg + plus)*p*q
            ga.append(residual)
            gb.append(x*residual)
            haa.append(weight)
            hab.append(x*weight)
            hbb.append(x*x*weight)
        u, v, aa, ab, bb = map(fsum, (ga, gb, haa, hab, hbb))
        det = aa*bb - ab*ab
        if det <= 0:
            return None
        da, db = (bb*u - ab*v)/det, (aa*v - ab*u)/det
        if max(abs(da), abs(db)) <= 1e-10:
            slope = b / scale
            intercept = a - slope*center
            return (intercept, slope) if isfinite(intercept) and isfinite(slope) else None
        current = loss(a, b)
        step = 1.0
        for _ in range(40):
            next_a, next_b = a + step*da, b + step*db
            if isfinite(next_a) and isfinite(next_b) and loss(next_a, next_b) <= current + 1e-14:
                a, b = next_a, next_b
                break
            step *= .5
        else:
            return None
    return None


def _calibration(scored, model):
    n = len(scored)
    pos = sum(r.toy_outcome for r in scored)
    groups = _outcome_groups(scored, model, _logit)
    clipped = sum(not CAL_EPS <= getattr(r, model) <= 1 - CAL_EPS for r in scored)
    fit = None
    if not n:
        reason = 'no_matched_rows'
    elif pos in (0, n):
        reason = 'single_class'
    elif len(groups) == 1:
        reason = 'constant_probability'
    else:
        pos_x = [x for x, (_, plus) in groups if plus]
        neg_x = [x for x, (neg, _) in groups if neg]
        if pos_x[0] >= neg_x[-1] or neg_x[0] >= pos_x[-1]:
            reason = 'separation'
        else:
            fit = _logistic_fit(groups, pos, n)
            reason = None if fit is not None else 'fit_did_not_converge'
    intercept, slope = fit if fit is not None else (None, None)
    return {'intercept': intercept, 'slope': slope, 'n': n, 'positives': pos,
            'clipped': clipped, 'undefined_reason': reason}


def evaluate_fixture(rows):
    """Return a JSON-compatible report, without reading files or fitting forecasts."""
    rows = _validated(rows)
    counts, intersection = _counts_and_intersection(rows)
    by_lead = {}
    for lead in LEADS:
        scored = [r for r in rows if r.lead == lead and _scored(r)]
        brier = {m: _mean(_loss(r, m) for r in scored) for m in MODELS}
        brier.update(delta=_mean(_delta(r) for r in scored), n=len(scored))
        by_lead[lead] = {'brier': brier, 'counts': counts[lead],
                         'baseline_skill': {b: _skill(scored, b) for b in ('climatology', 'geomagnetic')},
                         'reliability': {m: _reliability(scored, m) for m in MODELS},
                         'calibration': {m: _calibration(scored, m) for m in MODELS},
                         'auc': {m: _auc(scored, m) for m in MODELS}}
    missing = [lead for lead, report in by_lead.items() if not report['brier']['n']]
    estimate = None if missing else _mean(report['brier']['delta'] for report in by_lead.values())
    draws = _bootstrap_draws(rows)
    primary = {'estimate': estimate, 'missing_leads': missing,
               **_uncertainty(draws['summary'], draws)}
    primary['decision'] = _decision(primary['interval_95'])
    primary['undefined_reason'] = ('lead_without_scored_pairs' if missing else
                                   'no_valid_bootstrap_draws' if primary['interval_95'] is None else None)
    return {'scope': 'synthetic_fixtures_only', 'by_lead': by_lead, 'primary': primary,
            'all_five_intersection': intersection,
            'lead_intervals': {lead: _uncertainty(ds, draws) for lead, ds in draws['leads'].items()}}
