"""Table definitions (runbook B8 item 1 and Appendix A.4) and CSV/Markdown/LaTeX writers."""
import csv
import io
from dataclasses import dataclass, field

from .fmt import RULES, fmt, tex
from .schema import BASELINES, LEADS, MODELS, SENSITIVITY_PLAN, STAGES, sensitivity_label

MODEL_NAME = {'history': 'History-aware', 'latest': 'Latest-only'}
BASELINE_NAME = {'climatology': 'Climatology (training-fold rate)',
                 'geomagnetic': 'Geomagnetic logistic (|MLAT|, Kp, product)'}
DECISION_TEXT = {'history_better': 'history better', 'history_worse': 'history worse',
                 'inconclusive': 'inconclusive', 'undefined': 'undefined'}


@dataclass(frozen=True)
class Num:
    value: object
    kind: str
    path: str
    quantity: str

    @property
    def text(self):
        return fmt(self.value, self.kind)


@dataclass(frozen=True)
class Text:
    text: str


@dataclass
class Table:
    stem: str
    title: str
    caption: str
    columns: list
    rows: list = field(default_factory=list)
    caption_nums: list = field(default_factory=list)  # numbers embedded in the caption text


def _summary_cells(p, base, label):
    iv = p['interval_95']
    lo = Num(iv[0] if iv else None, 'delta', f'{base}.interval_95' + ('[0]' if iv else ''), f'{label}: 95% interval lower')
    hi = Num(iv[1] if iv else None, 'delta', f'{base}.interval_95' + ('[1]' if iv else ''), f'{label}: 95% interval upper')
    return [Num(p['estimate'], 'delta', f'{base}.estimate', f'{label}: equal-weight mean paired Brier difference'),
            lo, hi, Text(DECISION_TEXT[p['decision']])]


def table1_primary(r):
    p = r['primary']
    b = p['bootstrap']
    reason = p['undefined_reason'] or ''
    attempted = Num(b['attempted'], 'count', 'primary.bootstrap.attempted', 'Primary: bootstrap resamples (caption)')
    seed = Num(b['seed'], 'count', 'primary.bootstrap.seed', 'Primary: bootstrap seed (caption)')
    t = Table('table1_primary_summary', 'Primary summary',
              'Equal-weight mean over the five leads of the paired Brier difference '
              '(history-aware minus latest-only, calibrated probabilities; negative favours history). '
              '95% percentile interval from a block bootstrap resampling event blocks jointly across leads '
              f'({attempted.text} resamples, seed {seed.text}). Decision rule fixed in the protocol: history better '
              'if the interval lies entirely below zero, worse if entirely above, otherwise inconclusive. The second '
              'row (secondary outcome) restricts rows to cell-windows scored at all five leads; its interval is '
              'descriptive and does not change the primary decision.',
              ['Estimand', 'Estimate', '95% lower', '95% upper', 'Decision', 'Event blocks',
               'Valid draws', 'Invalid draws', 'Undefined reason'])
    t.rows.append([Text('Mean paired Brier difference, 5 leads')] + _summary_cells(p, 'primary', 'Primary')
                  + [Num(b['blocks'], 'count', 'primary.bootstrap.blocks', 'Primary: event blocks'),
                     Num(b['valid'], 'count', 'primary.bootstrap.valid', 'Primary: valid bootstrap draws'),
                     Num(b['invalid'], 'count', 'primary.bootstrap.invalid', 'Primary: invalid bootstrap draws'),
                     Text(reason)])
    t.rows.append(_intersection_row(r['intersection_summary']))
    t.caption_nums = [attempted, seed]
    return t


def _intersection_row(s):
    """Secondary (protocol section 5): primary estimand restricted to cell-windows scored at all five leads."""
    label = Text('Secondary: same estimand, cell-windows scored at all five leads')
    if s['status'] == 'not_run':
        return [label] + [Num(None, 'delta', 'intersection_summary.primary', f'Intersection: {q} (not run)')
                          for q in ('estimate', 'lower', 'upper')] + [Text('not run'), Text(''), Text(''), Text(''),
                                                                     Text(s['reason'])]
    p, b = s['primary'], s['primary']['bootstrap']
    return ([label] + _summary_cells(p, 'intersection_summary.primary', 'Intersection')
            + [Num(b['blocks'], 'count', 'intersection_summary.primary.bootstrap.blocks', 'Intersection: event blocks'),
               Num(b['valid'], 'count', 'intersection_summary.primary.bootstrap.valid', 'Intersection: valid draws'),
               Num(b['invalid'], 'count', 'intersection_summary.primary.bootstrap.invalid', 'Intersection: invalid draws'),
               Text(p['undefined_reason'] or '')])


def table2_per_lead(r):
    t = Table('table2_per_lead_brier', 'Per-lead Brier scores and paired differences',
              'Brier scores on rows scored by both models (calibrated probabilities). Difference = history-aware '
              'minus latest-only; 95% percentile interval per lead from the same joint block bootstrap as the '
              'primary summary. n = jointly scored rows at that lead.',
              ['Lead (min)', 'n scored', 'Brier history-aware', 'Brier latest-only', 'Difference',
               '95% lower', '95% upper'])
    for lead in LEADS:
        br = r['by_lead'][lead]['brier']
        iv = r['lead_intervals'][lead]['interval_95']
        base = f'by_lead.{lead}.brier'
        t.rows.append([Text(lead), Num(br['n'], 'count', f'{base}.n', f'Lead {lead}: jointly scored rows'),
                       Num(br['history'], 'brier', f'{base}.history', f'Lead {lead}: Brier history-aware'),
                       Num(br['latest'], 'brier', f'{base}.latest', f'Lead {lead}: Brier latest-only'),
                       Num(br['delta'], 'delta', f'{base}.delta', f'Lead {lead}: paired Brier difference'),
                       Num(iv[0] if iv else None, 'delta', f'lead_intervals.{lead}.interval_95' + ('[0]' if iv else ''),
                           f'Lead {lead}: difference 95% lower'),
                       Num(iv[1] if iv else None, 'delta', f'lead_intervals.{lead}.interval_95' + ('[1]' if iv else ''),
                           f'Lead {lead}: difference 95% upper')])
    return t


def table3_skill(r):
    t = Table('table3_skill_vs_baselines', 'Brier skill against climatology and the geomagnetic baseline',
              'Skill = 1 - BS_model / BS_baseline on rows where the baseline is also available (n). '
              'Baselines are fitted on training folds only.',
              ['Lead (min)', 'Baseline', 'n', 'Baseline Brier', 'Skill history-aware', 'Skill latest-only',
               'Undefined reason'])
    for lead in LEADS:
        for b in BASELINES:
            sk = r['by_lead'][lead]['baseline_skill'][b]
            base = f'by_lead.{lead}.baseline_skill.{b}'
            t.rows.append([Text(lead), Text(BASELINE_NAME[b]),
                           Num(sk['n'], 'count', f'{base}.n', f'Lead {lead} {b}: matched rows'),
                           Num(sk['baseline_brier'], 'brier', f'{base}.baseline_brier', f'Lead {lead} {b}: baseline Brier'),
                           Num(sk['skill']['history'], 'skill', f'{base}.skill.history', f'Lead {lead} {b}: skill history-aware'),
                           Num(sk['skill']['latest'], 'skill', f'{base}.skill.latest', f'Lead {lead} {b}: skill latest-only'),
                           Text(sk['undefined_reason'] or '')])
    return t


def table4_counts(r):
    t = Table('table4_counts_per_lead', 'Planned, issued, verified and scored counts',
              'Planned = cell-window rows at the lead; issued = both models produced a probability; verified = '
              'outcome resolved; scored = issued and verified. Percentages use the planned rows at that lead; the '
              'all-five-lead intersection row uses the union of planned cell-windows as denominator and is reported '
              'separately, not as the primary denominator.',
              ['Lead (min)', 'Planned', 'Issued', 'Issued %', 'Verified', 'Verified %', 'Scored', 'Scored %'])

    def row(label, counts, base):
        cells = [Text(label), Num(counts['planned']['n'], 'count', f'{base}.planned.n', f'{label}: planned')]
        for s in STAGES[1:]:
            cells += [Num(counts[s]['n'], 'count', f'{base}.{s}.n', f'{label}: {s}'),
                      Num(counts[s]['fraction'], 'pct', f'{base}.{s}.fraction', f'{label}: {s} share')]
        return cells

    for lead in LEADS:
        t.rows.append(row(lead, r['by_lead'][lead]['counts'], f'by_lead.{lead}.counts'))
    t.rows.append(row('All five (intersection)', r['all_five_intersection'], 'all_five_intersection'))
    return t


def table5_calibration(r):
    t = Table('table5_calibration_auc', 'Calibration intercept and slope, and descriptive ROC AUC',
              'Logistic recalibration of the outcome on the logit of the calibrated probability (intercept, slope) '
              'on jointly scored rows; ROC AUC is descriptive only and not used for any decision.',
              ['Lead (min)', 'Model', 'n', 'Positives', 'Intercept', 'Slope', 'ROC AUC', 'Undefined reason'])
    for lead in LEADS:
        for m in MODELS:
            cal = r['by_lead'][lead]['calibration'][m]
            auc = r['by_lead'][lead]['auc'][m]
            base = f'by_lead.{lead}'
            reason = cal['undefined_reason'] or auc['undefined_reason'] or ''
            t.rows.append([Text(lead), Text(MODEL_NAME[m]),
                           Num(cal['n'], 'count', f'{base}.calibration.{m}.n', f'Lead {lead} {m}: calibration n'),
                           Num(cal['positives'], 'count', f'{base}.calibration.{m}.positives', f'Lead {lead} {m}: positives'),
                           Num(cal['intercept'], 'calib', f'{base}.calibration.{m}.intercept', f'Lead {lead} {m}: calibration intercept'),
                           Num(cal['slope'], 'calib', f'{base}.calibration.{m}.slope', f'Lead {lead} {m}: calibration slope'),
                           Num(auc['value'], 'auc', f'{base}.auc.{m}.value', f'Lead {lead} {m}: ROC AUC'),
                           Text(reason)])
    return t


def _sens_row(s, idx_path, label, prespecified):
    sid = s['id']
    if s['status'] == 'not_run':
        cells = [Num(None, 'delta', f'{idx_path}.primary', f'{sid}: estimate (not run)'),
                 Num(None, 'delta', f'{idx_path}.primary', f'{sid}: lower (not run)'),
                 Num(None, 'delta', f'{idx_path}.primary', f'{sid}: upper (not run)'),
                 Text('not run'), Num(None, 'count', f'{idx_path}.scored_rows', f'{sid}: scored rows (not run)')]
    else:
        cells = _summary_cells(s['primary'], f'{idx_path}.primary', sid)
        cells.append(Num(s['scored_rows'], 'count', f'{idx_path}.scored_rows', f'{sid}: scored rows, all leads'))
    removed = s.get('dedup_removed_reports')
    note = s['reason'] or (s['primary'] or {}).get('undefined_reason') or ''
    return ([Text(sid), Text(label), Text('yes' if prespecified else 'post hoc'), Text(s['status'])] + cells
            + [Num(removed, 'count', f'{idx_path}.dedup_removed_reports', f'{sid}: reports removed by label-blind dedup')
               if removed is not None else Text(''), Text(note)])


def table6_sensitivities(r):
    policy = r['meta']['primary_cloud_policy']
    t = Table('table6_sensitivities', 'All prespecified sensitivity analyses (Appendix A.4) and any post hoc analyses',
              'Each row repeats the primary estimand under one change. P = primary analysis for reference. '
              'Analyses labelled post hoc were not in the frozen protocol. Rows not run or undefined carry the reason.',
              ['ID', 'Analysis', 'Prespecified', 'Status', 'Estimate', '95% lower', '95% upper', 'Decision',
               'Scored rows', 'Dedup removed', 'Note'])
    p = r['primary']
    scored_total = sum(r['by_lead'][l]['brier']['n'] for l in LEADS)
    prim = ([Text('P'), Text(f'Primary analysis (cloud: {policy.replace("_", "-")})'), Text('yes'),
             Text('complete' if p['estimate'] is not None else 'undefined')]
            + _summary_cells(p, 'primary', 'Primary')
            + [Num(scored_total, 'count', 'SUM(by_lead.*.brier.n)', 'Primary: scored rows, all leads'), Text(''),
               Text(p['undefined_reason'] or '')])
    t.rows.append(prim)
    for i, s in enumerate(r['sensitivities']):
        t.rows.append(_sens_row(s, f'sensitivities[{i}]', sensitivity_label(s['id'], policy), True))
    for i, s in enumerate(r.get('post_hoc', [])):
        t.rows.append(_sens_row(s, f'post_hoc[{i}]', s['label'], False))
    return t


def tableS1_reliability(r):
    t = Table('tableS1_reliability_bins', 'Reliability-diagram bins (supplement)',
              'Ten equal-count bins of calibrated probability per lead and model on jointly scored rows; '
              'observed rate = positives / n in the bin.',
              ['Lead (min)', 'Model', 'Bin', 'n', 'Positives', 'Mean probability', 'Observed rate'])
    for lead in LEADS:
        for m in MODELS:
            for i, b in enumerate(r['by_lead'][lead]['reliability'][m]):
                base = f'by_lead.{lead}.reliability.{m}[{i}]'
                t.rows.append([Text(lead), Text(MODEL_NAME[m]),
                               Num(b['bin'], 'count', f'{base}.bin', f'Lead {lead} {m}: bin index'),
                               Num(b['n'], 'count', f'{base}.n', f'Lead {lead} {m} bin {b["bin"]}: n'),
                               Num(b['positives'], 'count', f'{base}.positives', f'Lead {lead} {m} bin {b["bin"]}: positives'),
                               Num(b['mean_probability'], 'prob', f'{base}.mean_probability', f'Lead {lead} {m} bin {b["bin"]}: mean probability'),
                               Num(b['observed_rate'], 'prob', f'{base}.observed_rate', f'Lead {lead} {m} bin {b["bin"]}: observed rate')])
    return t


ALL_TABLES = (table1_primary, table2_per_lead, table3_skill, table4_counts, table5_calibration,
              table6_sensitivities, tableS1_reliability)


def table7_analysis_counts_leads(r):
    """AUR-054-real addition: per-analysis row counts and per-lead paired differences, copied verbatim from
    reports/<id>.json into b8.supplement by the adapter (counts are planned/labelled/positive model rows)."""
    policy = r['meta']['primary_cloud_policy']
    t = Table('table7_analysis_counts_and_lead_differences',
              'Row counts and per-lead paired Brier differences for the primary and every sensitivity analysis',
              'Planned rows = cell-window x lead rows entering the analysis; labelled rows have a resolved outcome; '
              'positive rows have outcome 1 (aurora reported seen). Cohort reports = reports in the analysis cohort. '
              'Per-lead differences are history-aware minus latest-only Brier scores on jointly scored rows; '
              'negative favours history. Analyses not in this run are marked.',
              ['ID', 'Analysis', 'Status', 'Cohort reports', 'Planned rows', 'Labelled rows', 'Positive rows',
               'Event blocks'] + [f'Difference {l} min' for l in LEADS] + ['Note'])
    sup = r['b8']['supplement']
    for aid in ('primary',) + tuple(p[0] for p in SENSITIVITY_PLAN):
        s = sup[aid]
        base = f'b8.supplement.{aid}'
        sid = 'P' if aid == 'primary' else aid
        label = 'Primary analysis' if aid == 'primary' else sensitivity_label(aid, policy)
        if s['status'] != 'present':
            cells = [Num(None, 'count', f'{base}.analysis', f'{sid}: {q} (not in this run)')
                     for q in ('cohort reports', 'planned rows', 'labelled rows', 'positive rows', 'event blocks')]
            cells += [Num(None, 'delta', f'{base}.by_lead', f'{sid}: lead {l} difference (not in this run)') for l in LEADS]
            t.rows.append([Text(sid), Text(label), Text('not in this run')] + cells + [Text(s['reason'])])
            continue
        a = s['analysis']
        cells = [Num(a['cohort_reports'], 'count', f'{base}.analysis.cohort_reports', f'{sid}: cohort reports'),
                 Num(a['planned_rows'], 'count', f'{base}.analysis.planned_rows', f'{sid}: planned rows'),
                 Num(a['labelled_rows'], 'count', f'{base}.analysis.labelled_rows', f'{sid}: labelled rows'),
                 Num(a['positive_rows'], 'count', f'{base}.analysis.positive_rows', f'{sid}: positive rows'),
                 Num(a['event_blocks'], 'count', f'{base}.analysis.event_blocks', f'{sid}: event blocks')]
        cells += [Num(s['by_lead'][l]['brier']['delta'], 'delta', f'{base}.by_lead.{l}.brier.delta',
                      f'{sid}: lead {l} paired Brier difference') for l in LEADS]
        note = []
        if a['row_filter']:
            note.append(f"row filter: {a['row_filter']}")
        if a['split_mode'] == 'forward':
            note.append('forward split: scored on the evaluation period only')
        t.rows.append([Text(sid), Text(label), Text('complete' if s['primary']['estimate'] is not None else 'undefined')]
                      + cells + [Text('; '.join(note))])
    return t


SUPPLEMENT_TABLES = (table7_analysis_counts_leads,)


# ---------------------------------------------------------------- writers

def to_csv(t):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(t.columns)
    for row in t.rows:
        w.writerow([c.text for c in row])
    return buf.getvalue()


def _md_escape(s):
    return s.replace('|', '\\|')


def to_md(t, banner):
    lines = []
    if banner:
        lines += [f'**{banner}**', '']
    lines += [f'**{t.title}.** {t.caption}', '',
              '| ' + ' | '.join(_md_escape(c) for c in t.columns) + ' |',
              '|' + '|'.join('---' for _ in t.columns) + '|']
    for row in t.rows:
        lines.append('| ' + ' | '.join(_md_escape(c.text) for c in row) + ' |')
    return '\n'.join(lines) + '\n'


def to_tex(t, banner):
    spec = ''.join('r' if isinstance(t.rows[0][i], Num) else 'l' for i in range(len(t.columns))) if t.rows else 'l' * len(t.columns)
    cap = tex(t.caption)
    if banner:
        cap = r'\textbf{' + tex(banner) + '} ' + cap
    out = ['% Generated by AUR-054 aur054.tables; do not edit by hand.',
           r'\begin{table}[htbp]', r'\centering', r'\scriptsize',
           r'\caption{\textbf{' + tex(t.title) + '.} ' + cap + '}',
           r'\label{tab:' + t.stem + '}',
           r'\begin{tabular}{' + spec + '}', r'\toprule',
           ' & '.join(tex(c) for c in t.columns) + r' \\', r'\midrule']
    for row in t.rows:
        out.append(' & '.join(tex(c.text) for c in row) + r' \\')
    out += [r'\bottomrule', r'\end{tabular}', r'\end{table}']
    return '\n'.join(out) + '\n'


def trace_rows(t, prefix):
    """One trace record per numeric cell: (output, locator, Num)."""
    for i, row in enumerate(t.rows, start=1):
        for j, cell in enumerate(row):
            if isinstance(cell, Num):
                yield (prefix + t.stem, f'row={i};col={j + 1};header={t.columns[j]}', cell)
    for k, cell in enumerate(t.caption_nums, start=1):
        yield (prefix + t.stem, f'caption;item={k}', cell)


def rule(kind):
    return RULES[kind]
