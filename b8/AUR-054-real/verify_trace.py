"""Independent number-trace checker for AUR-054 outputs (standard library only).

It does not import the aur054 package. It re-resolves every traced JSON path with its own
parser, re-rounds with exact Fraction arithmetic (production uses Decimal), compares each
traced number with the CSV, Markdown and LaTeX cells it claims to describe, checks that
every numeric table cell is traced, recomputes internal identities from the results object,
and checks figure files (PDF header/metadata, PNG 600 dpi).
Usage: python -B verify_trace.py RESULTS.json OUTDIR
"""
import csv
import hashlib
import json
import re
import struct
import sys
from fractions import Fraction
from pathlib import Path

LEADS = ['30', '60', '90', '120', '180']
DECIMALS = {'4 dp, half-even': (4, 1), '5 dp, half-even': (5, 1), '3 dp, half-even': (3, 1),
            '2 dp, half-even': (2, 1), 'x100, 1 dp, half-even': (1, 100), 'exact integer': (0, 1)}
NUMERIC = re.compile(r'^-?\d+(\.\d+)?$')
TOKEN = re.compile(r'([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]')


def resolve(obj, path):
    if path.startswith('SUM(') and path.endswith(')'):
        inner = path[4:-1]
        total = 0
        for lead in LEADS:
            total += resolve(obj, inner.replace('*', lead))
        return total
    cur = obj
    for seg in path.split('.'):
        if seg.isdigit():  # lead keys are strings of digits
            cur = cur[seg]
            continue
        for name, idx in TOKEN.findall(seg):
            cur = cur[name] if name else cur[int(idx)]
    return cur


def display(value, rounding):
    if value is None:
        return 'NA'
    d, scale = DECIMALS[rounding]
    if rounding == 'exact integer':
        return str(int(value))
    x = Fraction(value) * scale * 10 ** d
    q = round(x)  # Fraction.__round__ is round-half-even on the exact value
    sign = '-' if q < 0 else ''
    q = abs(q)
    s = str(q).rjust(d + 1, '0')
    return f'{sign}{s[:-d]}.{s[-d:]}' if d else f'{sign}{s}'


def read_csv(path):
    return list(csv.reader(path.read_text(encoding='utf-8').splitlines()))[1:]  # drop header


def md_rows(text):
    rows = [l for l in text.splitlines() if l.startswith('| ')]
    return [[c.strip() for c in re.split(r'(?<!\\)\|', l)[1:-1]] for l in rows[1:]]  # skip header


def tex_rows(text):
    body = text.split('\\midrule\n', 1)[1].split('\\bottomrule', 1)[0]
    out = []
    for line in body.strip().splitlines():
        cells = [c.strip().replace('$-$', '-') for c in line.rstrip().removesuffix('\\\\').split(' & ')]
        out.append(cells)
    return out


def png_dpi(path):
    data = path.read_bytes()
    i = data.find(b'pHYs')
    if i < 0:
        return None
    x, y, unit = struct.unpack('>IIB', data[i + 4:i + 13])
    return round(x * 0.0254) if unit == 1 else None


class Checker:
    def __init__(self):
        self.errors, self.checks = [], 0

    def ok(self, cond, msg):
        self.checks += 1
        if not cond:
            self.errors.append(msg)


def verify(results_path, outdir):
    results_path, outdir = Path(results_path), Path(outdir)
    raw = results_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    r = json.loads(raw)
    c = Checker()
    trace_file = outdir / next(p.name for p in outdir.glob('*number_trace.csv'))
    traces = list(csv.DictReader(trace_file.read_text(encoding='utf-8').splitlines()))
    c.ok(len(traces) > 0, 'empty trace')
    tables, traced_cells = {}, set()
    for t in traces:
        tid = t['trace_id']
        c.ok(t['source_sha256'] == digest, f'{tid}: results hash mismatch')
        c.ok(t['scope'] == r['meta']['scope'], f'{tid}: scope mismatch')
        try:
            value = resolve(r, t['json_path'])
        except (KeyError, IndexError, TypeError) as e:
            c.ok(False, f'{tid}: path {t["json_path"]} does not resolve ({e!r})')
            continue
        c.ok(json.dumps(value) == t['full_value'], f'{tid}: full value {t["full_value"]} != source {value!r}')
        c.ok(display(value, t['rounding']) == t['displayed_value'],
             f'{tid}: displayed {t["displayed_value"]} != independent rounding {display(value, t["rounding"])}')
        if t['formats'] != 'csv;md;tex':
            for ext in ('pdf', 'png'):
                c.ok((outdir / f'{t["output"]}.{ext}').is_file(), f'{tid}: missing {t["output"]}.{ext}')
            continue
        if t['output'] not in tables:
            tables[t['output']] = {
                'csv': read_csv(outdir / f'{t["output"]}.csv'),
                'md': md_rows((outdir / f'{t["output"]}.md').read_text(encoding='utf-8')),
                'tex': tex_rows((outdir / f'{t["output"]}.tex').read_text(encoding='utf-8')),
                'md_text': (outdir / f'{t["output"]}.md').read_text(encoding='utf-8')}
        loc = dict(kv.split('=', 1) if '=' in kv else (kv, '') for kv in t['locator'].split(';'))
        if 'caption' in loc:
            caption = tables[t['output']]['md_text'].split('\n| ', 1)[0]
            c.ok(re.search(rf'(?<![\d.]){re.escape(t["displayed_value"])}(?![\d.])', caption) is not None,
                 f'{tid}: caption value not found')
            continue
        i, j = int(loc['row']) - 1, int(loc['col']) - 1
        traced_cells.add((t['output'], i, j))
        for fmt in ('csv', 'md', 'tex'):
            try:
                cell = tables[t['output']][fmt][i][j]
            except IndexError:
                c.ok(False, f'{tid}: {fmt} cell ({i + 1},{j + 1}) missing')
                continue
            c.ok(cell == t['displayed_value'], f'{tid}: {fmt} cell {cell!r} != traced {t["displayed_value"]!r}')
    # Coverage: every numeric or NA cell in every table must be traced.
    for name in sorted(p.stem for p in outdir.glob('*table*.csv')):
        rows = tables.get(name, {}).get('csv') or read_csv(outdir / f'{name}.csv')
        for i, row in enumerate(rows):
            for j, cell in enumerate(row):
                if NUMERIC.match(cell) or cell == 'NA':
                    if j == 0 and NUMERIC.match(cell) and cell in LEADS:
                        continue  # lead labels are design constants, not results
                    c.ok((name, i, j) in traced_cells, f'{name}: untraced number {cell!r} at row {i + 1} col {j + 1}')
    # Internal identities recomputed from the results object.
    bl = r['by_lead']
    deltas = [bl[l]['brier']['delta'] for l in LEADS]
    p = r['primary']
    if all(d is not None for d in deltas):
        c.ok(abs(sum(deltas) / 5 - p['estimate']) < 1e-12, 'primary estimate != mean of lead deltas')
    else:
        c.ok(p['estimate'] is None, 'primary defined although a lead is undefined')
    for l in LEADS:
        e = bl[l]
        if e['brier']['n']:
            c.ok(abs(e['brier']['history'] - e['brier']['latest'] - e['brier']['delta']) < 1e-12,
                 f'lead {l}: delta != history - latest')
        cnt = e['counts']
        c.ok(cnt['planned']['n'] >= cnt['issued']['n'] >= cnt['scored']['n'] and cnt['verified']['n'] >= cnt['scored']['n'],
             f'lead {l}: count stages not nested')
        for s in ('planned', 'issued', 'verified', 'scored'):
            if cnt[s]['denominator']:
                c.ok(abs(cnt[s]['n'] / cnt[s]['denominator'] - cnt[s]['fraction']) < 1e-12, f'lead {l}: {s} fraction')
        for b in ('climatology', 'geomagnetic'):
            sk = e['baseline_skill'][b]
            for m in ('history', 'latest'):
                if sk['skill'][m] is not None:
                    c.ok(abs(1 - sk['model_brier'][m] / sk['baseline_brier'] - sk['skill'][m]) < 1e-12,
                         f'lead {l} {b} {m}: skill identity')
        for m in ('history', 'latest'):
            bins = e['reliability'][m]
            c.ok(sum(x['n'] for x in bins) in (0, e['brier']['n']), f'lead {l} {m}: bins do not sum to n')
            for x in bins:
                c.ok(abs(x['positives'] / x['n'] - x['observed_rate']) < 1e-12, f'lead {l} {m}: bin rate')
    iv = p['interval_95']
    want = 'undefined' if iv is None else 'history_better' if iv[1] < 0 else 'history_worse' if iv[0] > 0 else 'inconclusive'
    c.ok(p['decision'] == want, 'primary decision inconsistent with interval')
    t1 = next((v for k, v in tables.items() if k.endswith('table1_primary_summary')), None)
    c.ok(t1 is not None and len(t1['csv']) == 2 and t1['csv'][1][0].startswith('Secondary'),
         'table1 must carry the primary row and the all-five-lead intersection row')
    t6 = next((v for k, v in tables.items() if k.endswith('table6_sensitivities')), None)
    ids = [row[0] for row in t6['csv']] if t6 else []
    for sid in ['P', 'S1a', 'S1b', 'S2', 'S3', 'S4a', 'S4b', 'S5a', 'S5b', 'S6', 'S7', 'S8', 'S9']:
        c.ok(sid in ids, f'table6 lacks {sid}')
    # Figure files.
    scope = r['meta']['scope']
    for pdf in sorted(outdir.glob('*.pdf')):
        data = pdf.read_bytes()
        c.ok(data.startswith(b'%PDF-'), f'{pdf.name}: not a PDF')
        c.ok(f'{scope} AUR-054 output'.encode() in data, f'{pdf.name}: scope metadata missing')
        c.ok(b'/CreationDate' not in data, f'{pdf.name}: timestamp in PDF')
        if scope == 'SYNTHETIC':
            c.ok(pdf.name.startswith('SYNTHETIC_'), f'{pdf.name}: synthetic file not labelled')
        png = pdf.with_suffix('.png')
        c.ok(png.is_file() and png_dpi(png) == 600, f'{png.name}: missing or not 600 dpi')
    if scope == 'SYNTHETIC':
        for f in outdir.iterdir():
            c.ok(f.name.startswith('SYNTHETIC_'), f'{f.name}: synthetic output without SYNTHETIC prefix')
    return c, len(traces), digest


if __name__ == '__main__':
    checker, n, digest = verify(sys.argv[1], sys.argv[2])
    print(f'results sha256 {digest}; trace rows {n}; checks {checker.checks}; errors {len(checker.errors)}')
    for e in checker.errors[:50]:
        print('ERROR', e)
    sys.exit(1 if checker.errors else 0)
