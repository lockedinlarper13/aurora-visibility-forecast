"""Gate B8 self-check for one AUR-054-real package (standard library only; does not import aur054 or numpy).

Checks (runbook section 6, Gate B8: "single-run record complete; every table and figure number traced;
primary summary defined (or reported as undefined with reason); all nine sensitivities present or each
missing one explained; no deviation unlogged") plus the B8 task checks:

 G1 provenance      every source file hash in b8_input.json matches the run directory now; in results mode
                    the schema keys equal results.json byte-for-byte (as JSON) and the rebuild from
                    reports equals results.json (except meta.run_end_utc); in rebuild mode they equal the reports
 G2 completeness    final: 13 analyses, 12 sensitivities complete/undefined, results.json, run_record.json,
                    END + "validated" log lines, time log "run_end_utc ... exit 0";
                    test: every analysis not in the run is marked "not in this run" in Tables 6/7 and Figure S1
 G3 decision rule   protocol.md SHA-256 equals meta.protocol_sha256 and contains the frozen §5 rule; the decision
                    of the primary, the intersection and every sensitivity is recomputed from its interval;
                    estimate = equal-weight mean of the five lead differences; bootstrap seed/draws as frozen
 G4 recomputation   from the per-row prediction files (exact Fraction arithmetic): per-lead counts, Brier scores,
                    differences, the five-lead mean and baseline skills, for every analysis in the run
 G5 number trace    the independent verify_trace.py passes (every table cell traced, rounding re-derived), and
                    every trace row's origin file hash and origin JSON value match the run files
 G6 no SYNTHETIC    no output name, text, PDF text/metadata or PNG text chunk contains "synthetic"
                    (the PDF text extractor is positive-controlled on an AUR-054 SYNTHETIC figure)
 G7 counts          stage nesting, per-analysis row identities, protocol §1.8 label-blind counts for the primary,
                    the §6.4 dedup count, scored-row totals
 G8 example map     2024, lead 60, labelled "development data" (data and figure text); window and cells
                    re-derived label-blind from the prediction file by the pre-run rule
 G9 outputs         every table in CSV+MD+TeX, every figure in PDF+600-dpi PNG, no PDF timestamp
 G10 determinism    a second independent build is byte-identical, file by file

Usage: python -B -m b8.gate_b8 RUN_DIR OUTDIR REBUILD_DIR --mode {test,final} --timelog PATH --protocol PATH
Writes OUTDIR/GATE_B8.json and OUTDIR/GATE_B8.md; exit 0 only if every check passes.
"""
import csv
import gzip
import hashlib
import json
import math
import re
import sys
import zlib
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import verify_trace  # noqa: E402  (stdlib-only independent checker copied from AUR-054)

LEADS = ('30', '60', '90', '120', '180')
ORDER = ('primary', 'S1a', 'S1b', 'S2', 'S3', 'S4a', 'S4b', 'S5a', 'S5b', 'S6', 'S7', 'S8', 'S9')
TABLE_STEMS = ('table1_primary_summary', 'table2_per_lead_brier', 'table3_skill_vs_baselines', 'table4_counts_per_lead',
               'table5_calibration_auc', 'table6_sensitivities', 'tableS1_reliability_bins',
               'table7_analysis_counts_and_lead_differences')
FIG_STEMS = ('fig1_reliability', 'fig2_paired_differences', 'fig3_example_map_development_data', 'figS1_sensitivity_forest')
RULE_TEXT = ('the history model is better if the whole interval lies below zero, worse if it lies above zero, '
             'and inconclusive otherwise')
PROTOCOL_COUNTS = {'cellwindows': 16543, 'reports': 21215, 'planned_rows': 82715, 'event_blocks': 350, 'dedup': 106}
GATE_FILES = ('GATE_B8.json', 'GATE_B8.md', 'SHA256SUMS')
TOL = dict(rel_tol=1e-9, abs_tol=1e-12)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def close(a, b):
    if a is None or b is None:
        return a is None and b is None
    return math.isclose(a, b, **TOL)


def decision(iv):
    return 'undefined' if iv is None else 'history_better' if iv[1] < 0 else 'history_worse' if iv[0] > 0 else 'inconclusive'


class Gate:
    def __init__(self):
        self.items = {}

    def check(self, gid, cond, msg):
        it = self.items.setdefault(gid, {'checks': 0, 'errors': [], 'notes': []})
        it['checks'] += 1
        if not cond:
            it['errors'].append(msg)

    def note(self, gid, msg):
        self.items.setdefault(gid, {'checks': 0, 'errors': [], 'notes': []})['notes'].append(msg)


# ---------------------------------------------------------------- PDF/PNG text (stdlib)

def _pdf_string_bytes(tok):
    out, i = bytearray(), 0
    while i < len(tok):
        ch = tok[i]
        if ch == 0x5C and i + 1 < len(tok):            # backslash escape
            nxt = tok[i + 1]
            if 0x30 <= nxt <= 0x37:
                j = i + 1
                while j < len(tok) and j < i + 4 and 0x30 <= tok[j] <= 0x37:
                    j += 1
                out.append(int(tok[i + 1:j], 8) & 0xFF)
                i = j
                continue
            out.append({ord('n'): 10, ord('r'): 13, ord('t'): 9, ord('b'): 8, ord('f'): 12}.get(nxt, nxt))
            i += 2
            continue
        out.append(ch)
        i += 1
    return bytes(out)


def pdf_text(path):
    """Concatenated text of every TJ/Tj operator in every Flate stream (matplotlib Type 42: UTF-16BE)."""
    data = Path(path).read_bytes()
    words = []
    for m in re.finditer(rb'stream\r?\n(.*?)\r?\nendstream', data, re.S):
        try:
            s = zlib.decompress(m.group(1))
        except zlib.error:
            continue
        for arr in re.finditer(rb'\[(.*?)\]\s*TJ|\(((?:\\.|[^\\)])*)\)\s*Tj', s, re.S):
            body = arr.group(1) if arr.group(1) is not None else b'(' + arr.group(2) + b')'
            raw = b''.join(_pdf_string_bytes(x) for x in re.findall(rb'\(((?:\\.|[^\\)])*)\)', body, re.S))
            try:
                txt = raw.decode('utf-16-be') if len(raw) % 2 == 0 and raw[:1] == b'\x00' else raw.decode('latin-1')
            except UnicodeDecodeError:
                txt = raw.decode('latin-1')
            words.append(txt)
    return '\n'.join(words)


def png_text_chunks(path):
    data = Path(path).read_bytes()
    out, i = [], 8
    while i + 8 <= len(data):
        n = int.from_bytes(data[i:i + 4], 'big')
        typ = data[i + 4:i + 8]
        if typ in (b'tEXt', b'iTXt', b'zTXt'):
            out.append(data[i + 8:i + 8 + n].decode('latin-1'))
        i += 12 + n
    return out


# ---------------------------------------------------------------- independent recomputation

def load_predictions(path):
    with gzip.open(path, 'rt', newline='') as f:
        return list(csv.DictReader(f))


def recompute(rows, forward):
    out = {}
    for L in LEADS:
        rs = [r for r in rows if r['lead_min'] == L and (not forward or r['forward_role'] == '2')]
        issued = [r for r in rs if r['p_history'] and r['p_latest']]
        verified = [r for r in rs if r['label'] != '']
        scored = [r for r in issued if r['label'] != '']
        n = len(scored)
        bh = sum((Fraction(r['p_history']) - int(r['label'])) ** 2 for r in scored)
        bl = sum((Fraction(r['p_latest']) - int(r['label'])) ** 2 for r in scored)
        e = {'planned': len(rs), 'issued': len(issued), 'verified': len(verified), 'scored': n,
             'history': float(bh / n) if n else None, 'latest': float(bl / n) if n else None,
             'delta': float((bh - bl) / n) if n else None, 'positives': sum(int(r['label']) for r in scored),
             'skill': {}}
        for base in ('climatology', 'geomagnetic'):
            m = [r for r in scored if r[f'p_{base}']]
            if m:
                bb = sum((Fraction(r[f'p_{base}']) - int(r['label'])) ** 2 for r in m)
                e['skill'][base] = {'n': len(m)}
                for mod in ('history', 'latest'):
                    bm = sum((Fraction(r[f'p_{mod}']) - int(r['label'])) ** 2 for r in m)
                    e['skill'][base][mod] = float(1 - bm / bb) if bb else None
        out[L] = e
    d = [out[L]['delta'] for L in LEADS]
    est = None if any(x is None for x in d) else float(sum(Fraction(x) for x in d) / 5)
    return out, est


def example_window(rows):
    """Pre-run rule, re-derived from the prediction file with no label column used for the choice."""
    cnt = Counter(r['window_start_utc'] for r in rows if r['lead_min'] == '60' and r['window_start_utc'].startswith('2024-'))
    best = max(sorted(cnt), key=lambda w: cnt[w])           # max returns the first (earliest) maximum
    cells = sorted((float(r['cell_lat_south']), float(r['cell_lon_west']), float(r['cell_deg']),
                    float(r['p_history']) if r['p_history'] else None, float(r['p_latest']) if r['p_latest'] else None,
                    int(r['label']) if r['label'] != '' else None)
                   for r in rows if r['lead_min'] == '60' and r['window_start_utc'] == best)
    return best, cnt[best], cells


def scan_synthetic(outdir, g):
    """G6: no output may carry a SYNTHETIC label (names, text, PDF text and metadata, PNG text chunks)."""
    for f in sorted(Path(outdir).iterdir()):
        if f.name in GATE_FILES:
            continue
        g.check('G6', 'synthetic' not in f.name.lower(), f'{f.name}: SYNTHETIC in file name')
        if f.suffix in ('.csv', '.md', '.tex', '.json'):
            g.check('G6', 'synthetic' not in f.read_text(encoding='utf-8').lower(), f'{f.name}: synthetic in text')
        elif f.suffix == '.pdf':
            data = f.read_bytes()
            g.check('G6', b'REAL AUR-054 output' in data and b'SYNTHETIC' not in data.upper(), f'{f.name}: metadata')
            g.check('G6', 'synthetic' not in pdf_text(f).lower(), f'{f.name}: synthetic in PDF text')
        elif f.suffix == '.png':
            g.check('G6', not any('synthetic' in x.lower() for x in png_text_chunks(f)), f'{f.name}: PNG text chunk')


# ---------------------------------------------------------------- the gate

def resolve_origin(run, cache, ofile, opath):
    if ofile not in cache:
        cache[ofile] = json.loads((run / ofile).read_text())
    return verify_trace.resolve(cache[ofile], opath)


def run_gate(run, outdir, rebuild, mode, timelog, protocol):
    run, outdir, rebuild = Path(run), Path(outdir), Path(rebuild)
    g = Gate()
    b8in_path = outdir / 'b8_input.json'
    r = json.loads(b8in_path.read_text())
    b8 = r['b8']
    present = b8['analyses_present']
    missing = b8['analyses_not_in_run']
    g.check('G2', b8['mode'] == mode, f'b8_input mode {b8["mode"]} != requested {mode}')
    g.check('G2', present + missing and sorted(present + missing, key=ORDER.index) == list(ORDER), 'analysis bookkeeping')

    # G1 provenance
    for rel, h in sorted(b8['sources_sha256'].items()):
        g.check('G1', sha256(run / rel) == h, f'{rel}: hash changed since adaptation')
    core = [k for k in r if k != 'b8']
    if b8['results_source'] == 'results.json':
        res = json.loads((run / 'results.json').read_text())
        g.check('G1', sorted(core) == sorted(res), 'b8_input keys != results.json keys')
        for k in res:
            g.check('G1', r.get(k) == res[k], f'b8_input.{k} != results.json')
        g.check('G1', b8['rebuild_equals_results_json'] is True,
                f'rebuild from reports != results.json: {b8["rebuild_differences"]}')
    else:
        g.check('G1', mode == 'test', 'rebuilt-from-reports input is allowed in test mode only')
        prim = json.loads((run / 'reports/primary.json').read_text())
        for k in ('primary', 'by_lead', 'lead_intervals', 'all_five_intersection'):
            g.check('G1', r[k] == prim[k], f'{k} != reports/primary.json')
        irep = json.loads((run / 'reports/primary_all_five_intersection.json').read_text())
        g.check('G1', r['intersection_summary']['primary'] == irep['primary'], 'intersection != report')
    for s in r['sensitivities']:
        if s['id'] in present:
            rep = json.loads((run / f'reports/{s["id"]}.json').read_text())
            g.check('G1', s['primary'] == rep['primary'], f'{s["id"]}: primary block != reports')
    for aid in present:
        rep = json.loads((run / f'reports/{aid}.json').read_text())
        sup = b8['supplement'][aid]
        g.check('G1', sup['primary'] == rep['primary'] and all(
            sup['by_lead'][L]['brier'] == rep['by_lead'][L]['brier'] and sup['by_lead'][L]['counts'] == rep['by_lead'][L]['counts']
            for L in LEADS), f'supplement.{aid} != reports/{aid}.json')
        g.check('G1', all(sup['analysis'][k] == rep['analysis'][k] for k in sup['analysis'] if k != 'cohort_reports')
                and sup['analysis']['cohort_reports'] == rep['analysis']['cohort']['reports'], f'supplement.{aid}.analysis')

    # G2 completeness
    tl = Path(timelog).read_text() if Path(timelog).is_file() else ''
    finished = re.search(r'^run_end_utc \S+ exit 0$', tl, re.M) is not None
    if mode == 'final':
        g.check('G2', not missing, f'final mode with analyses not in run: {missing}')
        g.check('G2', all(s['status'] in ('complete', 'undefined') for s in r['sensitivities']), 'a sensitivity is not run')
        for s in r['sensitivities']:
            if s['status'] == 'undefined':
                g.check('G2', bool(s['reason']), f'{s["id"]}: undefined without reason')
        g.check('G2', b8['results_source'] == 'results.json', 'final mode needs results.json')
        g.check('G2', (run / 'run_record.json').is_file(), 'run_record.json missing')
        g.check('G2', b8['run_log']['results_validated_logged'] and b8['run_log']['end_logged_utc'] is not None,
                'run_log lacks the validated/END lines')
        g.check('G2', finished, f'{timelog}: no "run_end_utc ... exit 0" line')
    else:
        g.note('G2', f'TEST MODE: analyses not in this run: {missing or "none"}; time log finished={finished}')
        t6 = list(csv.reader((outdir / 'table6_sensitivities.csv').read_text().splitlines()))[1:]
        t7 = list(csv.reader((outdir / 'table7_analysis_counts_and_lead_differences.csv').read_text().splitlines()))[1:]
        for aid in missing:
            row6 = next((x for x in t6 if x[0] == aid), None)
            row7 = next((x for x in t7 if x[0] == aid), None)
            g.check('G2', row6 is not None and row6[3] == 'not_run' and row6[-1].startswith('not in this run'),
                    f'table6 does not mark {aid} as not in this run')
            g.check('G2', row7 is not None and row7[2] == 'not in this run', f'table7 does not mark {aid}')
        g.check('G2', 'not in this run' in pdf_text(outdir / 'figS1_sensitivity_forest.pdf') or not missing,
                'figure S1 lacks the "not in this run" marks')
        for p in sorted(outdir.glob('table*.md')):
            g.check('G2', 'TEST BUILD' in p.read_text(), f'{p.name}: test banner missing')

    # G3 decision rule
    ptext = Path(protocol).read_text(encoding='utf-8')
    g.check('G3', sha256(protocol) == r['meta']['protocol_sha256'], 'protocol.md SHA-256 != meta.protocol_sha256')
    g.check('G3', b8['run_log']['freeze_gate']['protocol_sha256'] == r['meta']['protocol_sha256'], 'freeze-gate hash mismatch')
    g.check('G3', RULE_TEXT in ' '.join(ptext.split()), 'frozen §5 decision rule text not found in protocol.md')
    g.check('G3', r['meta']['bootstrap_seed'] == 20261206 and r['meta']['bootstrap_draws'] == 10000, 'bootstrap meta')
    summaries = [('primary', r['primary']), ('I', r['intersection_summary']['primary'])]
    summaries += [(s['id'], s['primary']) for s in r['sensitivities'] if s['primary'] is not None]
    for sid, p in summaries:
        g.check('G3', p['decision'] == decision(p['interval_95']), f'{sid}: decision {p["decision"]} != rule')
        g.check('G3', p['bootstrap']['seed'] == 20261206 and p['bootstrap']['attempted'] == 10000, f'{sid}: bootstrap')
        g.check('G3', (p['estimate'] is None) == (p['interval_95'] is None), f'{sid}: estimate/interval definedness')
    d = [r['by_lead'][L]['brier']['delta'] for L in LEADS]
    if any(x is None for x in d):
        g.check('G3', r['primary']['estimate'] is None and r['primary']['undefined_reason'], 'undefined primary needs reason')
    else:
        g.check('G3', close(sum(d) / 5, r['primary']['estimate']), 'primary estimate != mean of lead differences')
    t1 = list(csv.reader((outdir / 'table1_primary_summary.csv').read_text().splitlines()))
    g.check('G3', t1[1][4] == r['primary']['decision'].replace('_', ' '), 'table1 decision text')

    # G4 independent recomputation from prediction rows
    preds = {}
    for aid in present:
        rows = load_predictions(run / f'predictions/{aid}_predictions.csv.gz')
        preds[aid] = rows if aid == 'primary' else None
        mine, est = recompute(rows, forward=(b8['supplement'][aid]['analysis']['split_mode'] == 'forward'))
        sup = b8['supplement'][aid]
        for L in LEADS:
            m, b, c = mine[L], sup['by_lead'][L]['brier'], sup['by_lead'][L]['counts']
            for st in ('planned', 'issued', 'verified', 'scored'):
                g.check('G4', m[st] == c[st]['n'], f'{aid} lead {L} {st}: {m[st]} vs {c[st]["n"]}')
            for k in ('history', 'latest', 'delta'):
                g.check('G4', close(m[k], b[k]), f'{aid} lead {L} brier {k}: {m[k]} vs {b[k]}')
        g.check('G4', close(est, sup['primary']['estimate']), f'{aid}: estimate {est} vs {sup["primary"]["estimate"]}')
        if aid == 'primary':
            for L in LEADS:
                for base in ('climatology', 'geomagnetic'):
                    sk = r['by_lead'][L]['baseline_skill'][base]
                    ms = mine[L]['skill'].get(base)
                    g.check('G4', ms is not None and ms['n'] == sk['n'], f'primary lead {L} {base} n')
                    for mod in ('history', 'latest'):
                        g.check('G4', ms is not None and close(ms[mod], sk['skill'][mod]),
                                f'primary lead {L} {base} skill {mod}')
                g.check('G4', mine[L]['positives'] == r['by_lead'][L]['auc']['history']['positives'], f'lead {L} positives')
    g.note('G4', f'recomputed from per-row predictions with exact Fraction arithmetic: {present}')

    # G5 number trace
    checker, ntrace, digest = verify_trace.verify(b8in_path, outdir)
    g.check('G5', not checker.errors, f'verify_trace errors: {checker.errors[:10]}')
    g.note('G5', f'verify_trace: {ntrace} trace rows, {checker.checks} checks, {len(checker.errors)} errors')
    traces = list(csv.DictReader((outdir / 'number_trace.csv').read_text(encoding='utf-8').splitlines()))
    cache, by_origin = {}, Counter()
    em_cells = {}
    for t in traces:
        of, op = t['origin_file'], t['origin_json_path']
        by_origin[of] += 1
        if of == 'not in this run':
            g.check('G5', t['full_value'] == 'null', f'{t["trace_id"]}: value for an analysis not in this run')
            continue
        if '+' in of:          # example-map cells: checked against the independent re-derivation in G8
            em_cells[t['json_path']] = t['full_value']
            g.check('G5', t['origin_sha256'] == '+'.join(b8['sources_sha256'][p] for p in of.split('+')),
                    f'{t["trace_id"]}: origin hash')
            continue
        g.check('G5', t['origin_sha256'] == sha256(run / of), f'{t["trace_id"]}: origin hash for {of}')
        try:
            v = resolve_origin(run, cache, of, op)
        except (KeyError, IndexError, TypeError) as e:
            g.check('G5', False, f'{t["trace_id"]}: origin path {of}:{op} does not resolve ({e!r})')
            continue
        g.check('G5', json.dumps(v) == t['full_value'], f'{t["trace_id"]}: origin value {v!r} != {t["full_value"]}')
    g.note('G5', f'trace rows by origin file: {dict(sorted(by_origin.items()))}')

    # G6 no SYNTHETIC anywhere in the outputs
    positive = pdf_text(HERE / 'fixtures/SYNTHETIC_fig2_paired_differences.pdf')
    g.check('G6', 'SYNTHETIC' in positive, 'positive control: extractor did not find SYNTHETIC in the AUR-054 fixture PDF')
    scan_synthetic(outdir, g)
    g.check('G6', r['meta']['scope'] == 'REAL', 'meta.scope is not REAL')

    # G7 counts consistency
    for aid in present:
        a = b8['supplement'][aid]['analysis']
        bl = b8['supplement'][aid]['by_lead']
        ls = a['label_stats']
        forward = a['split_mode'] == 'forward'
        for L in LEADS:
            c = bl[L]['counts']
            g.check('G7', c['planned']['n'] >= c['issued']['n'] >= c['scored']['n'] and c['verified']['n'] >= c['scored']['n'],
                    f'{aid} lead {L}: stages not nested')
            g.check('G7', c['scored']['n'] == bl[L]['brier']['n'], f'{aid} lead {L}: scored != brier n')
        g.check('G7', ls.get('label_0', 0) + ls.get('label_1', 0) + ls.get('label_none', 0) == ls['cellwindows'],
                f'{aid}: label stats do not sum to cell-windows')
        if not forward:
            g.check('G7', sum(bl[L]['counts']['planned']['n'] for L in LEADS) == a['planned_rows'], f'{aid}: planned rows')
            g.check('G7', sum(bl[L]['counts']['verified']['n'] for L in LEADS) == a['labelled_rows'], f'{aid}: labelled rows')
        if not forward and not a['row_filter']:
            g.check('G7', a['planned_rows'] == 5 * ls['cellwindows'], f'{aid}: planned != 5 x cell-windows')
            g.check('G7', a['labelled_rows'] == 5 * (ls.get('label_0', 0) + ls.get('label_1', 0)), f'{aid}: labelled rows')
            g.check('G7', a['positive_rows'] == 5 * ls.get('label_1', 0), f'{aid}: positive rows')
            g.check('G7', len({bl[L]['counts']['planned']['n'] for L in LEADS}) == 1, f'{aid}: planned differs by lead')
    pa = b8['supplement']['primary']['analysis']
    g.check('G7', pa['label_stats']['cellwindows'] == PROTOCOL_COUNTS['cellwindows'], 'primary cell-windows != protocol §1.8')
    g.check('G7', pa['cohort_reports'] == PROTOCOL_COUNTS['reports'], 'primary reports != protocol §1.8')
    g.check('G7', pa['planned_rows'] == PROTOCOL_COUNTS['planned_rows'], 'primary planned rows != protocol §1.8')
    g.check('G7', pa['event_blocks'] == PROTOCOL_COUNTS['event_blocks'], 'primary event blocks != protocol §1.8')
    for L in LEADS:
        g.check('G7', r['by_lead'][L]['counts']['planned']['n'] == PROTOCOL_COUNTS['cellwindows'], f'lead {L} planned')
    for s in r['sensitivities']:
        if s['status'] != 'not_run':
            g.check('G7', s['scored_rows'] == sum(b8['supplement'][s['id']]['by_lead'][L]['brier']['n'] for L in LEADS),
                    f'{s["id"]}: scored_rows')
        if s['id'] == 'S4b' and s['status'] != 'not_run':
            g.check('G7', s.get('dedup_removed_reports') == PROTOCOL_COUNTS['dedup'], 'S4b dedup count != protocol §6.4 (106)')
    g.check('G7', r['all_five_intersection']['planned']['n'] == PROTOCOL_COUNTS['cellwindows'], 'intersection planned')

    # G8 example map
    em = r['example_map']
    g.check('G8', em['date_label'].startswith('2024') and 'development data' in em['date_label'], 'date label')
    g.check('G8', em['lead'] == 60, 'example map lead')
    ftext = pdf_text(outdir / 'fig3_example_map_development_data.pdf')
    g.check('G8', 'DEVELOPMENT DATA' in ftext, 'figure 3 text lacks DEVELOPMENT DATA')
    title = re.search(rb'/Title \(((?:\\.|[^\\)])*)\)', (outdir / 'fig3_example_map_development_data.pdf').read_bytes())
    g.check('G8', title is not None and _pdf_string_bytes(title.group(1)) == b'Example forecast map (development data)',
            'figure 3 PDF title metadata')
    best, ncells, cells = example_window(preds['primary'])
    g.check('G8', best == em['window_start_utc'], f'window {em["window_start_utc"]} != re-derived {best}')
    mine = sorted((c['lat_floor'], c['lon_floor'], c['cell_deg'], c['p_history'], c['p_latest'], c['outcome'])
                  for c in em['cells'])
    g.check('G8', mine == cells, 'example-map cells != re-derived cells')
    for path, fv in em_cells.items():
        m = re.match(r'example_map\.cells\[(\d+)\]\.(\w+)$', path)
        g.check('G8', m is not None and json.dumps(em['cells'][int(m.group(1))][m.group(2)]) == fv, f'{path}: traced value')
    g.note('G8', f'window {best} (issue {em["issue_time_utc"]}), {ncells} cell-windows at lead 60; '
                 f'rule: {em.get("selection_rule")}')

    # G9 outputs present and well formed
    names = {f.name for f in outdir.iterdir()}
    for stem in TABLE_STEMS:
        for ext in ('csv', 'md', 'tex'):
            g.check('G9', f'{stem}.{ext}' in names, f'missing {stem}.{ext}')
    for stem in FIG_STEMS:
        g.check('G9', f'{stem}.pdf' in names and f'{stem}.png' in names, f'missing {stem} pdf/png')
        if f'{stem}.png' in names:
            g.check('G9', verify_trace.png_dpi(outdir / f'{stem}.png') == 600, f'{stem}.png not 600 dpi')
        if f'{stem}.pdf' in names:
            data = (outdir / f'{stem}.pdf').read_bytes()
            g.check('G9', data.startswith(b'%PDF-') and b'/CreationDate' not in data, f'{stem}.pdf header/timestamp')
    g.check('G9', 'number_trace.csv' in names and 'outputs_manifest.json' in names, 'trace/manifest missing')

    # G10 determinism
    a_files = sorted(n for n in names if n not in GATE_FILES)
    b_files = sorted(f.name for f in rebuild.iterdir() if f.name not in GATE_FILES)
    g.check('G10', a_files == b_files, f'file lists differ: {set(a_files) ^ set(b_files)}')
    same = sum((outdir / n).read_bytes() == (rebuild / n).read_bytes() for n in a_files if n in b_files)
    g.check('G10', same == len(a_files), f'{len(a_files) - same} files differ between the two builds')
    g.note('G10', f'{same}/{len(a_files)} files byte-identical across two independent builds')

    ok = all(not it['errors'] for it in g.items.values())
    if mode == 'final':
        overall = 'PASS' if ok else 'FAIL'
    else:
        overall = (f'TEST PASS (incomplete run; not in this run: {", ".join(missing) or "none"})' if ok else 'FAIL')
    p = r['primary']
    report = {'overall': overall, 'mode': mode, 'run_dir': str(run), 'single_run_id': r['meta']['single_run_id'],
              'b8_input_sha256': digest,
              'primary': {'estimate': p['estimate'], 'interval_95': p['interval_95'], 'decision': p['decision'],
                          'undefined_reason': p['undefined_reason']},
              'items': g.items}
    return report


def write_reports(report, outdir):
    outdir = Path(outdir)
    (outdir / 'GATE_B8.json').write_text(json.dumps(report, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    p = report['primary']
    lines = [f'# Gate B8 self-check: {report["overall"]}', '',
             f'Mode `{report["mode"]}`; run `{report["run_dir"]}`; single-run id `{report["single_run_id"]}`; '
             f'b8_input.json SHA-256 `{report["b8_input_sha256"]}`.', '',
             f'Primary (full precision): estimate {p["estimate"]!r}, 95% interval {p["interval_95"]!r}, '
             f'decision **{p["decision"]}**' + (f' (undefined: {p["undefined_reason"]})' if p['undefined_reason'] else '') + '.',
             '', '| Item | Checks | Errors | Notes |', '|---|---:|---:|---|']
    for gid in sorted(report['items'], key=lambda x: int(x[1:])):
        it = report['items'][gid]
        lines.append(f'| {gid} | {it["checks"]} | {len(it["errors"])} | {"; ".join(it["notes"]).replace("|", "/")} |')
    errs = [(gid, e) for gid, it in sorted(report['items'].items()) for e in it['errors']]
    if errs:
        lines += ['', '## Errors', ''] + [f'- {gid}: {e}' for gid, e in errs[:100]]
    (outdir / 'GATE_B8.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main(argv):
    args = dict(zip(argv[3::2], argv[4::2]))
    run, outdir, rebuild = argv[:3]
    report = run_gate(run, outdir, rebuild, args['--mode'], args['--timelog'], args['--protocol'])
    write_reports(report, outdir)
    for gid in sorted(report['items'], key=lambda x: int(x[1:])):
        it = report['items'][gid]
        print(f'{gid}: {it["checks"]} checks, {len(it["errors"])} errors' + (f' -- {it["errors"][:3]}' if it['errors'] else ''))
    print(f'GATE B8: {report["overall"]}')
    return 0 if report['overall'].startswith(('PASS', 'TEST PASS')) else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
