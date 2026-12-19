"""Build every B8 table, figure and the number trace from one B8 input object.

AUR-054-real copy of AUR-054 aur054/build.py. Changes against the original (all for the real package):
* the input may carry a `b8` block (written by b8/adapter.py); in test mode every Markdown/LaTeX table and
  every figure carries a TEST-BUILD banner naming the analyses not in this run; final mode has no banner;
* number_trace.csv gains origin_file / origin_sha256 / origin_json_path: the run file each number came from;
* the supplementary per-analysis table (table7) is built when `b8.supplement` is present.
SYNTHETIC inputs (the AUR-054 fixture) still produce SYNTHETIC_-prefixed, watermarked outputs.

Usage: python -B -m aur054.build B8_INPUT.json OUTDIR
"""
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

from .figures import ALL_FIGURES
from .fmt import RULES
from .schema import validate
from .tables import ALL_TABLES, SUPPLEMENT_TABLES, to_csv, to_md, to_tex, trace_rows

TRACE_COLUMNS = ['trace_id', 'output', 'formats', 'locator', 'quantity', 'displayed_value', 'full_value',
                 'units', 'rounding', 'json_path', 'source_file', 'source_sha256', 'producer', 'scope',
                 'origin_file', 'origin_sha256', 'origin_json_path']
BANNER = 'SYNTHETIC FIXTURE - invented values that test rendering; not results.'


def test_banner(b8):
    return (f'TEST BUILD from run {b8["run_name"]} (mode test): analyses not in this run: '
            f'{", ".join(b8["analyses_not_in_run"]) or "none"}. Not the final B8 package.')


def _write(path, text):
    path.write_bytes(text.encode('utf-8'))


def build(results_path, outdir):
    results_path, outdir = Path(results_path), Path(outdir)
    raw = results_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    r = validate(json.loads(raw))
    scope = r['meta']['scope']
    b8 = r.get('b8')
    prefix = 'SYNTHETIC_' if scope == 'SYNTHETIC' else ''
    banner = BANNER if scope == 'SYNTHETIC' else None
    if b8 and b8['mode'] == 'test':
        banner = test_banner(b8)
    outdir.mkdir(parents=True, exist_ok=True)
    written, traced = [], []
    tables = ALL_TABLES + (SUPPLEMENT_TABLES if b8 else ())
    for make in tables:
        t = make(r)
        for ext, text in (('csv', to_csv(t)), ('md', to_md(t, banner)), ('tex', to_tex(t, banner))):
            _write(outdir / f'{prefix}{t.stem}.{ext}', text)
            written.append(f'{prefix}{t.stem}.{ext}')
        traced += [(o, 'csv;md;tex', loc, n, f'aur054.tables:{make.__name__}') for o, loc, n in trace_rows(t, prefix)]
    for make in ALL_FIGURES:
        files, trace = make(r, outdir, prefix, scope, banner if b8 else None)
        written += files
        traced += [(o, 'pdf;png', loc, n, f'aur054.figures:{make.__name__}') for o, loc, n in trace]
    if b8:
        from b8.origin import origin
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(TRACE_COLUMNS)
    for i, (output, formats, locator, num, producer) in enumerate(traced, start=1):
        decimals, scale, units, rounding = RULES[num.kind]
        if b8:
            ofile, opath = origin(num.path, b8, r['sensitivities'])
            parts = [b8['sources_sha256'].get(p, '') for p in ofile.split('+')]
            osha = '+'.join(parts) if all(parts) else ''
        else:
            ofile, opath, osha = '', '', ''
        w.writerow([f'T{i:05d}', output, formats, locator, num.quantity, num.text,
                    json.dumps(num.value), units, rounding, num.path, results_path.name, digest, producer, scope,
                    ofile, osha, opath])
    trace_name = f'{prefix}number_trace.csv'
    _write(outdir / trace_name, buf.getvalue())
    written.append(trace_name)
    manifest = {'results_file': results_path.name, 'results_sha256': digest, 'scope': scope,
                'outputs': sorted(written), 'trace_rows': len(traced)}
    if b8:
        manifest.update({'mode': b8['mode'], 'run_dir': b8['run_dir'], 'single_run_id': r['meta']['single_run_id'],
                         'results_source': b8['results_source'], 'analyses_not_in_run': b8['analyses_not_in_run']})
    _write(outdir / f'{prefix}outputs_manifest.json', json.dumps(manifest, indent=1, sort_keys=True) + '\n')
    return manifest


if __name__ == '__main__':
    m = build(sys.argv[1], sys.argv[2])
    print(f"{m['scope']}: {len(m['outputs'])} outputs, {m['trace_rows']} traced numbers, results sha256 {m['results_sha256']}")
