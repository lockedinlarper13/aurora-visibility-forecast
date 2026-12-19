"""Offline replay of the forecast deposit. Run through ../reproduce.sh (network denied; writes only in OUT).

Usage: python -B tools/replay.py OUT_DIR        (OUT_DIR must exist and be empty; reproduce.sh creates it)

Steps (every result is written to OUT_DIR/comparison.txt; exit 1 on any failure):
  1. Package membership and SHA-256 (tools/verify.py logic).
  2. Frozen inputs: protocol.md SHA-256 equals the frozen hash; the deposited AUR-053 code equals CODE_SHA256SUMS; every
     deposited pinned input equals the SHA-256 pin in the frozen common.py; the pre-run manifest verifies; the input
     manifest rows of the two Aurorasaurus files carry the pinned hashes (the raw files themselves are not deposited).
  3. Evaluation replay with the frozen AUR-053 code (imported from pipeline/AUR-053; only its path constants are
     re-pointed at this package): for every analysis in the run, the per-row table (analyses/<id>.npz) and the model
     predictions (models/<id>/predictions.npz) are re-scored by the frozen evaluator (pinned AUR-051 code; 10,000
     block-bootstrap draws, seed 20261206). Regenerated reports/<id>.json (and the primary all-five-lead
     intersection) must equal the deposited files byte for byte; the timestamped prediction tables
     (predictions/<id>_predictions.csv.gz) must equal after decompression; the hyperparameter/calibration tables must
     equal byte for byte; results.json (complete runs) must equal the rebuilt object except the two clock fields.
  4. B8 replay with the deposited AUR-054-real code: adapter -> two independent builds -> Gate B8 (which includes the
     independent Fraction recomputation from the prediction files and verify_trace) -> every table, figure, number
     trace and gate file compared with the deposited B8 output. The only normalisation: the absolute run-directory
     path recorded inside b8_input.json, outputs_manifest.json and the gate files, and the b8_input.json SHA-256 that
     depends on it, are mapped back to the recorded originals before the byte comparison.
Not replayed here: reading raw inputs, feature building and model fitting (see README; model refit is available
separately as `./reproduce.sh --refit ID OUT`).
"""
import gzip
import hashlib
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PKG / 'tools'))
import verify  # noqa: E402

ORIG_PRE = '/Users/leo/Aurora_Prepublication'
ORIG_DATA = '/Users/leo/Aurora_Data_v3'
PROTOCOL_SHA = 'a8c1def7cc26c834aab0d4a1c261e097d1ab7449c6ee124b318957ae9822923f'
ORDER = ('primary', 'S1a', 'S1b', 'S2', 'S3', 'S4a', 'S4b', 'S5a', 'S5b', 'S6', 'S7', 'S8', 'S9')

LINES, FAILS = [], []


def say(msg):
    print(msg, flush=True)
    LINES.append(msg)


def check(ok, label, detail=''):
    say(f"{'PASS' if ok else 'FAIL'}  {label}" + (f'  ({detail})' if detail else ''))
    if not ok:
        FAILS.append(label)
    return ok


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def deposit_info():
    info = json.loads((PKG / 'DEPOSIT_INFO.json').read_text())
    run = PKG / 'pipeline/AUR-053' / info['run_name']
    b8out = PKG / 'b8/AUR-054-real/out' / info['b8_out_name']
    return info, run, b8out


def step_frozen(info, run):
    say('== 2. frozen protocol, code and input pins')
    check(sha(PKG / 'protocol/protocol.md') == PROTOCOL_SHA, 'protocol/protocol.md SHA-256 = frozen hash', PROTOCOL_SHA[:16])
    a53 = PKG / 'pipeline/AUR-053'
    sums = [l.split('  ', 1) for l in (a53 / 'CODE_SHA256SUMS').read_text().splitlines() if l.strip()]
    bad = [n for h, n in sums if sha(a53 / n) != h]
    check(not bad and len(sums) >= 20, f'AUR-053 code equals CODE_SHA256SUMS ({len(sums)} files)', f'mismatch {bad}' if bad else '')
    sys.path.insert(0, str(a53))
    import common as c
    pins_total, pins_dep, pins_bad, ref = 0, 0, [], []
    man = PKG / 'inputs/manifest.csv'
    manrows = {}
    import csv
    with man.open(newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            manrows[r['path']] = r['sha256']
    for p, h in c.PINS.items():
        pins_total += 1
        s = str(p)
        if s.startswith(ORIG_PRE + '/'):
            q = PKG / 'pipeline' / s[len(ORIG_PRE) + 1:]
        elif s == ORIG_DATA + '/manifests/manifest.csv':
            q = man
        else:
            rel = s[len(ORIG_DATA) + 1:]
            ok = manrows.get(rel) == h
            ref.append(f'{rel}: manifest row sha256 {"matches" if ok else "DOES NOT match"} pin')
            if not ok:
                pins_bad.append(rel)
            continue
        pins_dep += 1
        if not q.is_file() or sha(q) != h:
            pins_bad.append(s)
    check(not pins_bad, f'input pins of the frozen common.py: {pins_dep} deposited files match; '
          f'{pins_total - pins_dep} raw files referenced by manifest rows', '; '.join(ref + [f'bad {pins_bad}' if pins_bad else '']).strip('; '))
    pm = json.loads((a53 / 'prerun/PRERUN_MANIFEST.json').read_text())
    bad = [rel for rel, h in pm['files'].items() if sha(a53 / rel) != h]
    check(not bad, f'pre-run (label-blind) manifest: {len(pm["files"])} files', f'mismatch {bad}' if bad else '')
    return c


def rebase_frozen(c):
    """Point the frozen module's path constants at this package (the frozen files themselves are unchanged)."""
    newpre = PKG / 'pipeline'
    def rb(p):
        s = str(p)
        return newpre / s[len(ORIG_PRE) + 1:] if s.startswith(ORIG_PRE + '/') else p
    c.PINS = {rb(p): h for p, h in c.PINS.items()}
    c.PRE, c.HERE, c.PC_DIR, c.PROTOCOL = newpre, newpre / 'AUR-053', rb(c.PC_DIR), PKG / 'protocol/protocol.md'


def step_eval(info, run, c, out):
    say('== 3. evaluation replay from the deposited per-row tables and model predictions (frozen AUR-053 code)')
    rebase_frozen(c)
    import numpy as np
    import evaluate as E          # loads the pinned AUR-051 evaluator from pipeline/AUR-051 (hash-checked)
    import run_all as RA          # imports only; main() is never called
    say(f'evaluator module: {E.ev.__file__}')
    lines = (run / 'run_log.txt').read_text(encoding='utf-8').splitlines()
    run_id = lines[0].split(' START ', 1)[1].strip()
    present = [a for a in ORDER if (run / 'reports' / f'{a}.json').is_file()]
    say(f'analyses in run: {present}')
    (out / 'eval/reports').mkdir(parents=True)
    (out / 'eval/predictions').mkdir()
    (out / 'eval/models').mkdir()
    reps, sens, ex = {}, [], None
    for aid in present:
        t0 = time.perf_counter()
        with np.load(run / 'analyses' / f'{aid}.npz', allow_pickle=False) as z:
            npz = {k: z[k] for k in z.files}
        with np.load(run / 'models' / aid / 'predictions.npz', allow_pickle=False) as z:
            pred = {k: z[k] for k in z.files}
        dep_rep_bytes = (run / 'reports' / f'{aid}.json').read_bytes()
        dep_rep = json.loads(dep_rep_bytes)
        erows, _ = RA.rows_for_eval(npz, pred, str(npz['split_mode']))
        rep = RA.jsonable(E.evaluate(erows))
        rep['analysis'] = dep_rep['analysis']      # cohort/assembly metadata (written by assemble.py, not by evaluation)
        b = (json.dumps(rep, indent=1, sort_keys=True) + '\n').encode()
        (out / 'eval/reports' / f'{aid}.json').write_bytes(b)
        check(b == dep_rep_bytes, f'[{aid}] reports/{aid}.json regenerated byte-identical',
              f"estimate {rep['primary']['estimate']!r}, decision {rep['primary']['decision']}, {len(erows)} rows")
        reps[aid] = rep
        finished = json.loads((run / 'models' / aid / 'model_audit.json').read_text())['meta']['finished_utc']
        pp = out / 'eval/predictions' / f'{aid}_predictions.csv.gz'
        RA.write_predictions(pp, aid, npz, pred, run_id, finished)
        a = gzip.decompress(pp.read_bytes())
        d = gzip.decompress((run / 'predictions' / f'{aid}_predictions.csv.gz').read_bytes())
        check(a == d, f'[{aid}] predictions/{aid}_predictions.csv.gz regenerated (decompressed text identical)',
              f"{a.count(b'\n') - 1} rows; compressed bytes {'identical' if pp.read_bytes() == (run / 'predictions' / f'{aid}_predictions.csv.gz').read_bytes() else 'differ (gzip container only)'}")
        mp = out / 'eval/models' / f'{aid}_selected_hyperparameters_and_calibration.csv'
        RA.model_summary(run / 'models' / aid / 'model_audit.json', mp)
        check(mp.read_bytes() == (run / 'models' / f'{aid}_selected_hyperparameters_and_calibration.csv').read_bytes(),
              f'[{aid}] models/{aid}_selected_hyperparameters_and_calibration.csv regenerated byte-identical')
        if aid == 'primary':
            irep = RA.jsonable(E.evaluate(E.intersection_rows(erows)))
            ib = (json.dumps(irep, indent=1, sort_keys=True) + '\n').encode()
            (out / 'eval/reports/primary_all_five_intersection.json').write_bytes(ib)
            check(ib == (run / 'reports/primary_all_five_intersection.json').read_bytes(),
                  '[primary] reports/primary_all_five_intersection.json regenerated byte-identical')
            reps['I'] = irep
            ex = RA.example_map(npz, pred)
        else:
            extra = {'label': RA.SENS_LABELS[aid]}
            if aid == 'S4b':
                extra['dedup_removed_reports'] = dep_rep['analysis']['cohort']['dedup_removed_reports']
            sens.append(RA.sens_entry(aid, rep, extra))
        say(f'      [{aid}] {time.perf_counter() - t0:.0f} s')
    if (run / 'results.json').is_file():
        dep = json.loads((run / 'results.json').read_text())
        res = RA.build_results(reps, sens, ex, run_id)
        res['meta']['run_start_utc'] = dep['meta']['run_start_utc']
        res['meta']['run_end_utc'] = dep['meta']['run_end_utc']
        rb = (json.dumps(res, indent=1, sort_keys=True, allow_nan=False) + '\n').encode()
        (out / 'eval/results.json').write_bytes(rb)
        check(rb == (run / 'results.json').read_bytes(), 'results.json rebuilt from the replayed reports byte-identical',
              'clock fields run_start_utc/run_end_utc copied from the deposited file')
    else:
        say(f'NOTE  results.json not in this run ({info["run_name"]}: run did not finish); compared per analysis only')


def step_b8(info, run, b8out, out):
    say('== 4. B8 results package replay (deposited AUR-054-real code)')
    code = PKG / 'b8/AUR-054-real'
    dep_in = json.loads((b8out / 'b8_input.json').read_text())
    mode, orig_run = dep_in['b8']['mode'], dep_in['b8']['run_dir']
    timelog = PKG / 'pipeline/AUR-053/logs' / f'{info["run_name"]}.time.log'
    A, B = out / 'b8/A', out / 'b8/B'
    for d in (A, B, out / 'tmp', out / 'mpl'):
        d.mkdir(parents=True)
    env = {'PATH': '/usr/bin:/bin', 'HOME': str(out), 'TMPDIR': str(out / 'tmp'), 'MPLCONFIGDIR': str(out / 'mpl'),
           'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONHASHSEED': '0', 'SOURCE_DATE_EPOCH': '0', 'LC_ALL': 'C', 'TZ': 'UTC'}
    def run_py(*args, log):
        r = subprocess.run([sys.executable, '-B', *args], cwd=code, env=env, capture_output=True, text=True)
        (out / log).write_text(r.stdout + '\n--- stderr ---\n' + r.stderr)
        return r
    rr = str(run.resolve())
    for d in (A, B):
        r = run_py('-m', 'b8.adapter', rr, str(d / 'b8_input.json'), '--mode', mode, log=f'b8_adapter_{d.name}.log')
        check(r.returncode == 0, f'adapter -> {d.name}/b8_input.json', r.stdout.strip()[-200:])
    check((A / 'b8_input.json').read_bytes() == (B / 'b8_input.json').read_bytes(), 'adapter output identical in two processes')
    for d in (A, B):
        r = run_py('-m', 'aur054.build', str(d / 'b8_input.json'), str(d), log=f'b8_build_{d.name}.log')
        check(r.returncode == 0, f'build {d.name} (tables, figures, number trace)', r.stdout.strip()[-120:])
    r = run_py('-m', 'b8.gate_b8', rr, str(A), str(B), '--mode', mode, '--timelog', str(timelog),
               '--protocol', str(PKG / 'protocol/protocol.md'), log='b8_gate.log')
    say('      ' + ' | '.join(l for l in r.stdout.splitlines() if l.startswith(('G', 'GATE'))))
    check(r.returncode == 0, f'Gate B8 re-run on the deposited run ({mode} mode)', r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:])
    new_sha = sha(A / 'b8_input.json')
    old_sha = sha(b8out / 'b8_input.json')
    def norm(b):
        return b.replace(rr.encode(), orig_run.encode()).replace(new_sha.encode(), old_sha.encode())
    a_in = norm((A / 'b8_input.json').read_bytes())
    check(sha_bytes(a_in) == old_sha, 'b8_input.json identical after mapping the run-directory path back',
          f'replay path {rr} -> recorded {orig_run}')
    listed = sorted(l.split('  ', 1)[1] for l in (b8out / 'SHA256SUMS').read_text().splitlines() if l.strip())
    produced = sorted(p.name for p in A.iterdir() if p.is_file())
    check(produced == listed, f'B8 file set equals the deposited set ({len(listed)} files + SHA256SUMS)',
          f'missing {sorted(set(listed) - set(produced))} extra {sorted(set(produced) - set(listed))}' if produced != listed else '')
    ident = normed = 0
    diffs = []
    for n in listed:
        a, d = (A / n).read_bytes() if (A / n).is_file() else b'', (b8out / n).read_bytes()
        if a == d:
            ident += 1
        elif norm(a) == d:
            normed += 1
        else:
            diffs.append(n)
    check(not diffs, f'every B8 output reproduced: {ident} byte-identical, {normed} identical after path/hash mapping',
          f'DIFFER: {diffs}' if diffs else '')
    sums = dict(reversed(l.split('  ', 1)) for l in (b8out / 'SHA256SUMS').read_text().splitlines() if l.strip())
    bad = [n for n in listed if sha(b8out / n) != sums[n]]
    check(not bad, 'deposited B8 SHA256SUMS verifies', f'{bad}' if bad else '')
    gate = json.loads((A / 'GATE_B8.json').read_text())
    tr = (A / 'number_trace.csv').read_text().count('\n') - 1
    say(f'      Gate overall: {gate["overall"]}; traced numbers: {tr}; checks per item: '
        + ', '.join(f'{k} {v["checks"]}' for k, v in sorted(gate['items'].items(), key=lambda kv: int(kv[0][1:]))))


def main(out):
    out = Path(out).resolve()
    if not out.is_dir() or any(out.iterdir()):
        sys.exit('OUT_DIR must exist and be empty')
    t0 = time.perf_counter()
    info, run, b8out = deposit_info()
    say(f'Forecast deposit replay: run {info["run_name"]} ({info["build_mode"]} build); B8 {info["b8_out_name"]}')
    say(f'python {sys.version.split()[0]} at {sys.executable}')
    say('== 1. package membership and SHA-256')
    try:
        n = verify.verify(PKG)
        check(True, f'package verified: {n} files, exact membership')
    except SystemExit as e:
        check(False, 'package verification', str(e))
    if not FAILS:
        c = step_frozen(info, run)
        step_eval(info, run, c, out)
        step_b8(info, run, b8out, out)
    say(f'== {"PASS" if not FAILS else "FAIL"}: {len(FAILS)} failed checks; {time.perf_counter() - t0:.0f} s')
    (out / 'comparison.txt').write_text('\n'.join(LINES) + '\n')
    return 1 if FAILS else 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('usage: python -B tools/replay.py OUT_DIR')
    sys.exit(main(sys.argv[1]))
