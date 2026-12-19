"""AUR-053 labels.py — the ONLY AUR-053 module that reads the Aurorasaurus outcome column.

Implements protocol §1.6 (cell-window label: 1 if any report has the outcome True, 0 if every
report has it False; reports with a missing outcome are dropped before aggregation) and the two
§6.4 mixed-window variants (drop disagreeing cell-windows; majority vote).

Guards:
- real files are read only after `freeze_gate()` verifies that protocol.md has the frozen SHA-256 and
  that the `protocol-frozen` tag (commit 2cae1f7) is an ancestor of (or equal to) HEAD;
- the input bytes must match the snapshot SHA-256 pins;
- the CSV is projected at parse time to (raw_row_num, time_start, outcome) only;
- every row's time_start must be < 2025-08-03T00:00Z (the sealed holdout is never read);
- the outcome text must be one of the recognised encodings, otherwise the run stops.
"""
from __future__ import annotations

import io
import subprocess
from collections import Counter

import common as c

OUTCOME_COLUMN = 'see_aurora'
LABEL_FIELDS = ('raw_row_num', 'time_start', OUTCOME_COLUMN)
TRUE_TEXT = frozenset({'true', '1', 't'})
FALSE_TEXT = frozenset({'false', '0', 'f'})
MISSING_TEXT = frozenset({'', 'nan', 'none', 'null', 'na'})
RULES = ('any', 'drop_mixed', 'majority')


class LabelGateError(RuntimeError):
    pass


def freeze_gate(repo=c.PRE):
    """Verify the frozen protocol and git state before any real label read."""
    data = (repo / 'protocol.md').read_bytes()
    if c.sha256_bytes(data) != c.PROTOCOL_SHA:
        raise LabelGateError('protocol.md SHA-256 differs from the frozen value')
    git = ['/usr/bin/git', '-C', str(repo)]
    env = {'PATH': '/usr/bin:/bin', 'GIT_CONFIG_NOSYSTEM': '1', 'HOME': str(c.HERE / 'home')}
    tag = subprocess.run(git + ['rev-parse', 'protocol-frozen^{commit}'], capture_output=True, text=True, env=env)
    head = subprocess.run(git + ['rev-parse', 'HEAD'], capture_output=True, text=True, env=env)
    if tag.returncode or head.returncode:
        raise LabelGateError(f'git rev-parse failed: {tag.stderr} {head.stderr}')
    if tag.stdout.strip() != c.FROZEN_COMMIT:
        raise LabelGateError('protocol-frozen tag does not point at the recorded freeze commit')
    anc = subprocess.run(git + ['merge-base', '--is-ancestor', 'protocol-frozen', 'HEAD'], env=env)
    if anc.returncode != 0:
        raise LabelGateError('HEAD is not at or after the protocol-frozen tag')
    frozen = subprocess.run(git + ['show', 'protocol-frozen:protocol.md'], capture_output=True, env=env)
    if c.sha256_bytes(frozen.stdout) != c.PROTOCOL_SHA:
        raise LabelGateError('protocol.md at the tag differs from the frozen SHA-256')
    return {'head': head.stdout.strip(), 'protocol_frozen_commit': tag.stdout.strip(),
            'protocol_sha256': c.PROTOCOL_SHA, 'head_at_or_after_tag': True}


def parse_outcome(value):
    s = '' if value is None else str(value).strip().lower()
    if s in TRUE_TEXT:
        return True
    if s in FALSE_TEXT:
        return False
    if s in MISSING_TEXT:
        return None
    raise c.InputError(f'unrecognised outcome encoding {value!r}')


def read_outcomes(path, src, gate, *, data: bytes | None = None):
    """{(src, raw_row_num): True/False/None} for one export. `data` is for synthetic fixtures only."""
    if not (isinstance(gate, dict) and gate.get('head_at_or_after_tag') and gate.get('protocol_sha256') == c.PROTOCOL_SHA):
        raise LabelGateError('labels may be read only after freeze_gate() passes')
    from pyarrow import csv as arrow
    import pyarrow as pa
    raw = c.pinned_bytes(path) if data is None else data
    convert = arrow.ConvertOptions(include_columns=list(LABEL_FIELDS), column_types={k: pa.string() for k in LABEL_FIELDS},
                                   strings_can_be_null=False)
    table = arrow.read_csv(io.BytesIO(raw), convert_options=convert)
    if table.column_names != list(LABEL_FIELDS):
        raise c.InputError('label projection differs')
    out, enc = {}, Counter()
    for r in table.to_pylist():
        if c.utc(r['time_start']) >= c.CUTOFF:
            raise c.InputError('row dated on/after 2025-08-03 encountered: sealed holdout must not be read')
        rid = (src, int(r['raw_row_num']))
        if rid in out:
            raise c.InputError(f'duplicate raw_row_num {rid}')
        out[rid] = parse_outcome(r[OUTCOME_COLUMN])
        enc[repr(r[OUTCOME_COLUMN])] += 1
    info = {'path': str(path), 'sha256': c.sha256_bytes(raw), 'rows': len(out), 'encodings': dict(sorted(enc.items())),
            'max_time_start_lt_cutoff': True}
    return out, info


def aggregate(cellwindows, outcomes, rule='any'):
    """cellwindows: key -> list of report ids. Returns (key -> 1/0/None, stats).
    any (§1.6): drop missing; None if nothing left; 1 if any True else 0.
    drop_mixed (§6.4a): as any, but None when both True and False remain.
    majority (§6.4b): None when #True == #False (ties, pre-specified), else the majority value."""
    if rule not in RULES:
        raise ValueError(rule)
    labels, st = {}, Counter()
    for key, rids in cellwindows.items():
        vals = [outcomes[rid] for rid in rids]
        st['reports'] += len(vals)
        st['reports_missing_outcome'] += sum(v is None for v in vals)
        t = sum(v is True for v in vals)
        f = sum(v is False for v in vals)
        if t + f == 0:
            lab = None
            st['cellwindows_all_missing'] += 1
        elif rule == 'any':
            lab = 1 if t else 0
        elif rule == 'drop_mixed':
            lab = None if (t and f) else (1 if t else 0)
        else:
            lab = None if t == f else (1 if t > f else 0)
        if t and f:
            st['cellwindows_mixed'] += 1
            if rule == 'majority' and t == f:
                st['cellwindows_majority_tie'] += 1
        labels[key] = lab
        st['cellwindows'] += 1
        st['label_1' if lab == 1 else 'label_0' if lab == 0 else 'label_none'] += 1
    return labels, dict(st)
