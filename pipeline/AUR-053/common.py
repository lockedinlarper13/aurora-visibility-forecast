"""AUR-053 shared, LABEL-BLIND helpers: paths, pins, pinned-module loader, report cohorts
(protocol §1.1-§1.5 and the cohort-changing sensitivities), label-blind dedup (§6.4 [A1]) and
event blocks / folds (§4.1-§4.2).

This module never reads the outcome column. The only module that may read it is labels.py.
Runs in the Aurora venv (pyarrow) and, for the block/fold helpers, in any Python >= 3.11.
"""
from __future__ import annotations

import hashlib
import io
import math
import random
import sys
import types
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path('/Users/leo/Aurora_Data_v3')                       # AUR040_ROOT
PRE = Path('/Users/leo/Aurora_Prepublication')
HERE = PRE / 'AUR-053'
PC_DIR = PRE / 'AUR-049/production-coverage'

PROTOCOL = PRE / 'protocol.md'
PROTOCOL_SHA = 'a8c1def7cc26c834aab0d4a1c261e097d1ab7449c6ee124b318957ae9822923f'
FROZEN_COMMIT = '2cae1f7769505c5bb0d8f899249a578426930792'

CLEAN = ROOT / 'raw/aurorasaurus/web_observations_2014-08-01_to_2025-08-02_cleaned.csv'
TRANS = ROOT / 'raw/aurorasaurus/web_observation_2014-08-01_to_2025-08-02_transformed.csv'
MANIFEST = ROOT / 'manifests/manifest.csv'

PINS = {
    CLEAN: 'a411123264b2b5d364047cc47f417cc9310c9525d8866e6d03dbb69c5e636c21',
    TRANS: 'ef3df3cafc43e41c96b73750a4875595bd869b14aca91361ea6fe4a8a8fbc6ca',
    MANIFEST: 'ae86035ae59199bc20607cfe51bb45776dd0a420770f2f85c905937bb8d3c112',
    PC_DIR / 'pc_common.py': 'c4fb79ca269d99ba1ea65dfd285736e9844a73bac7c7038df96a844131bedafd',
    PC_DIR / 'stage_features.py': '72573defd4ad54f686f586620598ae6c542c9414bef461f83e6f825e1403842a',
    PRE / 'AUR-049/b3.py': '81dfea6b6bd78077a03dd101d6fc47afb63bb1c0ff379be41e469a5a6264a7ce',
    PRE / 'AUR-051/evaluate_fixture.py': 'dc3641f15686526d46af252e5468c79676f203843bfa63d85d1187f722201e09',
    PRE / 'AUR-054/aur054/schema.py': 'cb5f3c0b0d3de5b1885d811970751f1f7c8a53254071a9e727767ddc8221bf4f',
    PC_DIR / 'run1/features.parquet': '3b26dc368fca029b228cab6539f546a47462892427596c7fecac4ec3f4523fe2',
    PC_DIR / 'run1/provenance.parquet': '3bde24b93d89eec72b08aac2b47e3fce3e2b6b7d6abd8094df4df75274a28871',
    PC_DIR / 'run1/work/geometry.csv': '5d77ada677e3147be5a71290c6b9888fb520b05481d43fbfb75647bd517d9f4a',
    PRE / 'AUR-047/b2_windows.csv': 'dd8d39baa511e1333277a4c298a0f28ddce6e4d1eb6f3be422bf13cf4f8c669d',
    PRE / 'AUR-047/b2_counts_and_folds.json': 'b470490399771086df5a87ba60768defb97029e092a01ddeee38685b03ed8164',
}

CUTOFF = datetime(2025, 8, 3, tzinfo=UTC)       # sealed holdout starts here; nothing at/after is read
PRIMARY_START = datetime(2021, 1, 1, tzinfo=UTC)
LEADS = (30, 60, 90, 120, 180)
SEED = 20261206

# Label-blind duplicate key of protocol §6.4 [A1] (outcome column excluded by construction).
KEY_FIELDS = ('address_state', 'height_id', 'address_country', 'colors', 'sky_id', 'activities_id', 'types', 'on_going')
CLEAN_FIELDS = ('raw_row_num', 'obs_id', 'time_start', 'time_end', 'st_y', 'st_x')
TRANS_FIELDS = ('raw_row_num', 'obs_id', 'time_start', 'time_end', 'st_y', 'st_x', 'timestamp') + KEY_FIELDS


class InputError(ValueError):
    pass


def need(ok, why):
    if not ok:
        raise InputError(why)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p) -> str:
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def pinned_bytes(path: Path) -> bytes:
    path = Path(path)
    need(path in PINS, f'unpinned input {path}')
    data = path.read_bytes()
    need(sha256_bytes(data) == PINS[path], f'SHA-256 pin mismatch: {path}')
    return data


def load_pinned_module(path: Path, name: str):
    """Exec a pinned source file as module `name` (read-only; no bytecode written)."""
    src = pinned_bytes(path)
    mod = types.ModuleType(name)
    mod.__file__ = str(path)
    sys.modules[name] = mod
    exec(compile(src.decode(), str(path), 'exec'), mod.__dict__)
    return mod


def labels_module_loaded() -> bool:
    return any(k.split('.')[-1] == 'labels' for k in sys.modules)


def outcome_column() -> str:
    """The outcome column name, taken from the pinned AUR-049 label-exclusion code (never typed here)."""
    pc = sys.modules.get('pc_common') or load_pinned_module(PC_DIR / 'pc_common.py', 'pc_common')
    return pc.OUTCOME_COLUMN


# ------------------------------------------------------------------ time / geometry helpers
def utc(value: str) -> datetime:
    t = datetime.fromisoformat(value)
    return t.astimezone(UTC) if t.tzinfo else t.replace(tzinfo=UTC)


def window_of(t: datetime) -> datetime:
    return t.replace(minute=(t.minute // 30) * 30, second=0, microsecond=0)


def cell_index(lat: float, lon: float, size: float):
    """(i, j) with south-west corner (i*size, j*size); size in {0.5, 1, 2} (exact binary floats)."""
    return math.floor(lat / size), math.floor(lon / size)


# ------------------------------------------------------------------ label-blind report reading
def read_reports_projected(path: Path, fields, *, data: bytes | None = None):
    """Rows of an Aurorasaurus export, projected at parse time to `fields` (outcome never allowed).
    Every row's time_start is asserted < 2025-08-03T00:00Z (sealed holdout never read)."""
    from pyarrow import csv as arrow
    import pyarrow as pa
    fields = tuple(fields)
    need(fields and len(set(fields)) == len(fields), 'bad projection')
    need(outcome_column() not in fields, 'outcome column requested by a label-blind reader')
    convert = arrow.ConvertOptions(include_columns=list(fields), column_types={k: pa.string() for k in fields})
    if data is None:
        data = pinned_bytes(path)
    table = arrow.read_csv(io.BytesIO(data), convert_options=convert)
    need(table.column_names == list(fields), 'materialised schema differs from projection')
    rows = table.to_pylist()
    for r in rows:
        need(utc(r['time_start']) < CUTOFF, 'Aurorasaurus row dated on/after 2025-08-03 (sealed holdout)')
    return rows


def load_reports(clean_rows=None, trans_rows=None):
    """All accepted weather-inclusive reports (protocol §1.1) over the full snapshot, label-blind.
    Returns list of dicts with src 'C' (cleaned) or 'A' (added from transformed)."""
    if clean_rows is None:
        clean_rows = read_reports_projected(CLEAN, CLEAN_FIELDS)
    if trans_rows is None:
        trans_rows = read_reports_projected(TRANS, TRANS_FIELDS)
    cleaned_ids = {r['obs_id'] for r in clean_rows}
    out = []
    seen = set()
    for src, rows in (('C', clean_rows), ('A', trans_rows)):
        for r in rows:
            t = utc(r['time_start'])
            need(t < CUTOFF, 'row after cutoff')
            end = utc(r['time_end']) if r.get('time_end') else None
            if src == 'A':
                if r['obs_id'] in cleaned_ids or r['sky_id'] not in ('clou', 'brig') or end is None:
                    continue
                if end - t >= timedelta(hours=12):
                    continue
            lat, lon = float(r['st_y']), float(r['st_x'])
            need(math.isfinite(lat) and math.isfinite(lon), 'non-finite coordinates')
            if abs(lat) >= 89.9:
                continue
            rid = (src, int(r['raw_row_num']))
            need(rid not in seen, f'duplicate report id {rid}')
            seen.add(rid)
            rec = {'src': src, 'rid': rid, 't': t, 'end': end, 'lat': lat, 'lon': lon, 'window': window_of(t)}
            if src == 'A':
                rec['timestamp'] = r['timestamp']
                rec['key'] = tuple(r[f] for f in KEY_FIELDS)
            out.append(rec)
    return out


def dedup_added(reports, size=1.0):
    """Protocol §6.4 [A1] label-blind dedup of ADDED reports: same time_start, time_end, derived
    duration, KEY_FIELDS, 1° cell and 30-min window; keep earliest submission timestamp, then lowest
    raw_row_num. Returns (kept_reports, removed_count)."""
    groups = defaultdict(list)
    keep = []
    for r in reports:
        if r['src'] != 'A':
            keep.append(r)
            continue
        cell = cell_index(r['lat'], r['lon'], size)
        groups[(r['t'], r['end'], r['end'] - r['t'], *r['key'], r['window'], cell)].append(r)
    removed = 0
    for members in groups.values():
        rank = sorted(((utc(m['timestamp']), m['rid'][1]), i) for i, m in enumerate(members))
        need(len({k for k, _ in rank}) == len(rank), 'unresolved timestamp/raw_row_num tie')
        keep.append(members[rank[0][1]])
        removed += len(members) - 1
    keep.sort(key=lambda r: r['rid'])
    return keep, removed


COHORTS = {
    # name: (period start or None for full snapshot, src filter, duration rule, grid size, dedup)
    'primary': (PRIMARY_START, None, None, 1.0, False),
    'cleaned': (PRIMARY_START, 'C', None, 1.0, False),
    'short30': (PRIMARY_START, None, 'le30', 1.0, False),
    'dedup': (PRIMARY_START, None, None, 1.0, True),
    'grid05': (PRIMARY_START, None, None, 0.5, False),
    'grid2': (PRIMARY_START, None, None, 2.0, False),
    'full': (None, None, None, 1.0, False),
}


def cohort(reports, name):
    """Label-blind cohort: returns (cellwindows dict key->list of report ids, info).
    key = (window_start, i, j) on a grid of `size` degrees."""
    start, src, dur, size, dedup = COHORTS[name]
    rs = [r for r in reports if (start is None or r['window'] >= start)]
    info = {'name': name, 'grid_deg': size, 'period_start': start.isoformat() if start else 'snapshot start',
            'reports_in_period': len(rs)}
    if src:
        rs = [r for r in rs if r['src'] == src]
    if dur == 'le30':
        excluded = {'no_time_end': 0, 'negative_duration': 0, 'over_30_min': 0}
        kept = []
        for r in rs:
            if r['end'] is None:
                excluded['no_time_end'] += 1
            elif r['end'] < r['t']:
                excluded['negative_duration'] += 1
            elif r['end'] - r['t'] > timedelta(minutes=30):
                excluded['over_30_min'] += 1
            else:
                kept.append(r)
        info['duration_exclusions'] = excluded
        rs = kept
    if dedup:
        rs, removed = dedup_added(rs, size)
        info['dedup_removed_reports'] = removed
    cws = defaultdict(list)
    for r in rs:
        i, j = cell_index(r['lat'], r['lon'], size)
        cws[(r['window'], i, j)].append(r['rid'])
    info.update(reports=len(rs), cleaned_reports=sum(r['src'] == 'C' for r in rs),
                added_reports=sum(r['src'] == 'A' for r in rs), cell_windows=len(cws),
                windows=len({k[0] for k in cws}))
    return dict(sorted(cws.items())), info


# ------------------------------------------------------------------ blocks and folds (§4.1-§4.2)
def blocks_and_folds(cellwindow_keys, n_leads=len(LEADS)):
    """Label-blind event blocks (gap >= 24 h) and seeded greedy fold balance, exactly as AUR-047 B2.
    Returns (window -> block number 1.., block number -> fold 1..5, fold table)."""
    per_window = defaultdict(int)
    for k in cellwindow_keys:
        per_window[k[0]] += 1
    blocks = []
    for w in sorted(per_window):
        if not blocks or w - blocks[-1][-1] >= timedelta(hours=24):
            blocks.append([])
        blocks[-1].append(w)
    rows = [sum(per_window[w] for w in b) * n_leads for b in blocks]
    seq = list(range(len(blocks)))
    random.Random(SEED).shuffle(seq)
    seq.sort(key=lambda i: -rows[i])
    folds = [{'fold': f, 'rows': 0, 'windows': 0, 'cell_windows': 0, 'blocks': 0} for f in range(1, 6)]
    fold_of_block = {}
    for i in seq:
        d = min(folds, key=lambda f: (f['rows'], f['fold']))
        d['rows'] += rows[i]
        d['blocks'] += 1
        d['windows'] += len(blocks[i])
        d['cell_windows'] += rows[i] // n_leads
        fold_of_block[i + 1] = d['fold']
    block_of_window = {w: i + 1 for i, b in enumerate(blocks) for w in b}
    return block_of_window, fold_of_block, folds


def rotation(k):
    """Protocol §4.3: evaluate fold k, calibrate fold k+1 (mod 5), train on the other three."""
    cal = k % 5 + 1
    return {'evaluate': k, 'calibrate': cal, 'train': [j for j in range(1, 6) if j not in (k, cal)]}


FORWARD = (datetime(2021, 1, 1, tzinfo=UTC), datetime(2024, 1, 1, tzinfo=UTC),
           datetime(2024, 7, 1, tzinfo=UTC), CUTOFF)


def forward_role(window_start: datetime):
    """Protocol §4.4 forward split by window start date: 0 train, 1 calibrate, 2 evaluate."""
    for i in range(3):
        if FORWARD[i] <= window_start < FORWARD[i + 1]:
            return i
    raise InputError(f'window outside forward split range {window_start}')
