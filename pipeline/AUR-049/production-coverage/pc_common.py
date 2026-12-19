"""AUR-049 production-coverage: shared, label-blind helpers (no model code, no labels).

Cohort code is copied (not imported) from AUR-049/source-balance/source_balance.py, SHA-256
3951f9188d078b1783505f5542352db4d24b835f1514781c7c9418d2c8bbff51 at copy time
(functions projection, read_projected, utc, build_cohort, binary_source, composition,
candidates), because that folder was being re-run and must not be touched. The feature
builder itself is AUR-049/b3.py, loaded read-only by SHA-256 pin (see load_b3).
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import sys
import types
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path('/Users/leo/Aurora_Data_v3')             # AUR040_ROOT
PRE = Path('/Users/leo/Aurora_Prepublication')
B3_PATH = PRE / 'AUR-049/b3.py'
GEO_DIR = PRE / 'AUR-049/physical-geometry'

CLEAN = ROOT / 'raw/aurorasaurus/web_observations_2014-08-01_to_2025-08-02_cleaned.csv'
TRANS = ROOT / 'raw/aurorasaurus/web_observation_2014-08-01_to_2025-08-02_transformed.csv'
MANIFEST = ROOT / 'manifests/manifest.csv'
B2_WINDOWS = PRE / 'AUR-047/b2_windows.csv'
ENDPOINT_AUDIT = PRE / 'AUR-049/coverage-readiness/endpoint_audit.jsonl'
B1_ADMISSION = PRE / 'AUR-047b/b1-exec/admission_manifest.jsonl'
B1_DATA = PRE / 'AUR-047b/b1-exec/data/manifest.jsonl'
CHECKPOINT = PRE / 'AUR-047b/message_manifest.jsonl'
FINAL_MESSAGES = ROOT / 'plans/gfs_final_messages.csv'

PINS = {
    CLEAN: 'a411123264b2b5d364047cc47f417cc9310c9525d8866e6d03dbb69c5e636c21',
    TRANS: 'ef3df3cafc43e41c96b73750a4875595bd869b14aca91361ea6fe4a8a8fbc6ca',
    MANIFEST: 'ae86035ae59199bc20607cfe51bb45776dd0a420770f2f85c905937bb8d3c112',
    B2_WINDOWS: 'dd8d39baa511e1333277a4c298a0f28ddce6e4d1eb6f3be422bf13cf4f8c669d',
    ENDPOINT_AUDIT: '7886f0793e5e0dfec804422d3eb4fcf59fca0b5baf07d9fbb225d98fa18a5982',
    B1_ADMISSION: '8e71e27de8300a0bbef4f4abff5cbdfb37fa17235ae92d3456bf75404db63646',
    B1_DATA: '617c6f7f03cd01bd17be97a32b98f451899562c280d44549c20192ef402a34c1',
    CHECKPOINT: 'e15bf545745eaf60bd5ebc3687259e1ae512cfff20438e6847e46ba08fb7056f',
    FINAL_MESSAGES: 'aed0ba5d80031f836428de198ff381feb536a37cb9a750170527621cfd0c58e3',
    B3_PATH: '81dfea6b6bd78077a03dd101d6fc47afb63bb1c0ff379be41e469a5a6264a7ce',
}

OUTCOME_COLUMN = 'see_aurora'
FORBIDDEN_COLUMNS = frozenset({
    OUTCOME_COLUMN, 'colors', 'colors_other', 'types', 'types_other', 'comment', 'image',
    'image_url', 'small_image_url', 'height_id', 'height_other', 'activities_id',
    'activities_other', 'sky_other', 'mlat', 'mlon', 'mlt', 'duration', 'location',
    'observer_id', 'redact_row', 'pii_redacted',
})
CLEAN_FIELDS = ('obs_id', 'time_start', 'st_y', 'st_x')
TRANS_FIELDS = ('obs_id', 'time_start', 'time_end', 'sky_id', 'st_y', 'st_x')
assert OUTCOME_COLUMN not in CLEAN_FIELDS + TRANS_FIELDS
assert not FORBIDDEN_COLUMNS.intersection(CLEAN_FIELDS + TRANS_FIELDS)

PRIMARY = datetime(2021, 1, 1, tzinfo=UTC)
DATA_CUTOFF = datetime(2025, 8, 3, tzinfo=UTC)   # nothing dated on/after this instant is used
LEADS = (30, 60, 90, 120, 180)
DELAY = 240
PATH_RX = re.compile(r'(?:^|/)(\d{10})/f(\d{3})\.grib2$')


class InputError(ValueError):
    pass


def need(ok, why):
    if not ok:
        raise InputError(why)


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    with Path(p).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def pinned_bytes(path: Path, verify=True) -> bytes:
    data = Path(path).read_bytes()
    if verify:
        need(Path(path) in PINS, f'unpinned control input {path}')
        need(sha256_bytes(data) == PINS[Path(path)], f'SHA-256 pin mismatch: {path}')
    return data


def labels_module_loaded() -> bool:
    return any(k.split('.')[-1] == 'labels' for k in sys.modules)


# ------------------------------------------------------------------ label-blind CSV access
def projection(fields, allowed):
    """pyarrow ConvertOptions for an explicit label-free projection. Rejects before any open."""
    fields = tuple(fields)
    if (not fields or len(set(fields)) != len(fields) or OUTCOME_COLUMN in fields
            or FORBIDDEN_COLUMNS.intersection(fields) or not set(fields) <= set(allowed)):
        raise InputError(f'projection rejected before input open: {fields}')
    from pyarrow import csv as arrow
    import pyarrow as pa
    return arrow.ConvertOptions(include_columns=list(fields), column_types={k: pa.string() for k in fields})


def read_projected(path: Path, fields, allowed, verify=True):
    from pyarrow import csv as arrow
    convert = projection(fields, allowed)          # raises before the file is opened
    data = pinned_bytes(path, verify)
    table = arrow.read_csv(io.BytesIO(data), convert_options=convert)
    assert OUTCOME_COLUMN not in table.column_names, 'outcome column materialised'
    need(table.column_names == list(fields), 'materialised schema differs from projection')
    return table.to_pylist(), {'path': str(path), 'sha256': sha256_bytes(data),
                               'columns': list(table.column_names), 'rows': table.num_rows}


# ------------------------------------------------------------------ cohort (protocol §1)
def utc(value: str) -> datetime:
    t = datetime.fromisoformat(value)
    return t.astimezone(UTC) if t.tzinfo else t.replace(tzinfo=UTC)


def observed(row) -> datetime:
    t = utc(row['time_start'])
    need(t < DATA_CUTOFF, 'observation dated after 2025-08-02 (sealed holdout boundary)')
    return t


def cell_window(row, t):
    lat, lon = float(row['st_y']), float(row['st_x'])
    need(math.isfinite(lat) and math.isfinite(lon), 'non-finite coordinates')
    if abs(lat) >= 89.9:
        return None
    return (t.replace(minute=(t.minute // 30) * 30, second=0, microsecond=0), math.floor(lat), math.floor(lon))


def build_cohort(clean_rows, trans_rows):
    cleaned_ids = {r['obs_id'] for r in clean_rows}
    comp = defaultdict(lambda: [0, 0])
    reports = [0, 0]
    for idx, rows in ((0, clean_rows), (1, trans_rows)):
        for r in rows:
            t = observed(r)
            if idx == 1:
                if r['obs_id'] in cleaned_ids or r['sky_id'] not in ('clou', 'brig') or not r['time_end']:
                    continue
                if utc(r['time_end']) - t >= timedelta(hours=12):
                    continue
            cw = cell_window(r, t)
            if cw is None or cw[0] < PRIMARY:
                continue
            comp[cw][idx] += 1
            reports[idx] += 1
    return dict(comp), {'cleaned_reports': reports[0], 'added_reports': reports[1]}


def binary_source(counts) -> str:
    return 'cleaned' if counts[0] > 0 else 'added'


def composition(counts) -> str:
    return 'cleaned_only' if counts[1] == 0 else 'added_only' if counts[0] == 0 else 'mixed'


# ------------------------------------------------------------------ GFS eligibility (§3 cloud row)
def candidates(target: datetime, issue: datetime, delay: int = DELAY):
    """Same-cycle AWS options newest first: init + delay <= issue, issue - init <= 24 h;
    exact hour -> one endpoint key, half hour -> both bracketing hourly keys from one cycle."""
    threshold = issue - timedelta(minutes=delay)
    top = threshold.replace(hour=threshold.hour // 6 * 6, minute=0, second=0, microsecond=0)
    floor = target.replace(minute=0, second=0, microsecond=0)
    out = []
    while issue - top <= timedelta(hours=24):
        if top.year >= 2021:
            h = (floor - top) // timedelta(hours=1)
            c = top.strftime('%Y%m%d%H')
            out.append(((c, h), (c, h + 1)) if target != floor else ((c, h),))
        top -= timedelta(hours=6)
    return tuple(out)


def select_cycle(target, issue, admitted, delay=DELAY):
    for opt in candidates(target, issue, delay):
        if all(k in admitted for k in opt):
            return opt
    return None


def cycle_dt(c: str) -> datetime:
    return datetime.strptime(c, '%Y%m%d%H').replace(tzinfo=UTC)


# ------------------------------------------------------------------ admitted GFS manifests
def _ckey(cycle_utc: str) -> str:
    return utc(cycle_utc).strftime('%Y%m%d%H')


def load_admitted_gfs(verify=True):
    """key (cycle, hour) -> dict(path, sha256, bytes, origin). Only admitted dispositions."""
    out, info = {}, []

    def add(key, path, digest, nbytes, origin):
        need(cycle_dt(key[0]) < DATA_CUTOFF, f'admitted GFS cycle after 2025-08-02: {key}')
        m = PATH_RX.search(str(path))
        need(m is not None and (m[1], int(m[2])) == key, f'path/key disagreement {path} {key}')
        if key in out:
            need(out[key]['sha256'] == digest, f'conflicting admitted bytes for {key}')
            return
        out[key] = {'path': str(path), 'sha256': digest, 'bytes': int(nbytes), 'origin': origin}

    raw = pinned_bytes(ENDPOINT_AUDIT, verify)
    n = 0
    for line in raw.decode().splitlines():
        r = json.loads(line)
        need(OUTCOME_COLUMN not in r, 'manifest carries outcome field')
        need(r['status'] in ('independently_verified', 'duplicate_verified_snapshot'), f'status {r["status"]}')
        base = ROOT if r['path'].startswith('raw/') else PRE / 'AUR-047b'
        add((r['cycle'], int(r['hour'])), base / r['path'], r['sha256'], r['bytes'], f'AUR-049 endpoint_audit ({r["source"]})')
        n += 1
    info.append({'path': str(ENDPOINT_AUDIT), 'sha256': sha256_bytes(raw), 'admitted_records': n})
    raw = pinned_bytes(B1_ADMISSION, verify)
    n = 0
    for line in raw.decode().splitlines():
        r = json.loads(line)
        need(r['disposition'] == 'admitted', f'disposition {r["disposition"]}')
        need(all(r['standard_04_25Z'].values()), 'admission standard flag false')
        add((_ckey(r['cycle_utc']), int(r['hour'])), Path(r['local_path']), r['payload_sha256'], r['bytes'], 'B1 admission (audit match)')
        n += 1
    info.append({'path': str(B1_ADMISSION), 'sha256': sha256_bytes(raw), 'admitted_records': n})
    raw = pinned_bytes(B1_DATA, verify)
    n = rej = 0
    for line in raw.decode().splitlines():
        r = json.loads(line)
        if r['disposition'] == 'admitted_new_fetch':
            add((_ckey(r['cycle_utc']), int(r['hour'])), PRE / 'AUR-047b/b1-exec' / r['path'], r['sha256'], r['bytes'], 'B1 new journaled fetch')
            n += 1
        else:
            need(r['disposition'] == 'missing_index', f'unknown disposition {r["disposition"]}')
            rej += 1
    info.append({'path': str(B1_DATA), 'sha256': sha256_bytes(raw), 'admitted_records': n, 'non_admitted_records': rej})
    return out, info


def load_recorded_gaps(verify=True):
    """Diagnostic only: key -> reason class for planned AWS keys recorded as absent."""
    gaps = {}
    for line in pinned_bytes(B1_DATA, verify).decode().splitlines():
        r = json.loads(line)
        if r['disposition'] == 'missing_index':
            gaps[(_ckey(r['cycle_utc']), int(r['hour']))] = 'missing_index_head404'
    for r in csv.DictReader(io.StringIO(pinned_bytes(FINAL_MESSAGES, verify).decode())):
        if r['source'] == 'AWS' and r['status'] == 'missing':
            gaps.setdefault((_ckey(r['cycle_utc']), int(r['forecast_hour'])), 'absent_in_complete_listing')
    for line in pinned_bytes(CHECKPOINT, verify).decode().splitlines():
        r = json.loads(line)
        if r['status'] == 'missing':
            gaps.setdefault((_ckey(r['cycle_utc']), int(r['hour'])), 'absent_in_complete_listing')
    return gaps


def gfs_missing_reason(target, issue, admitted, gaps):
    opts = candidates(target, issue)
    if not opts:
        return 'no_eligible_aws_cycle'
    missing_keys = [k for o in opts for k in o if k not in admitted]
    if all(k in gaps for k in missing_keys):
        kinds = {gaps[k] for k in missing_keys}
        return 'recorded_archive_gap:' + '+'.join(sorted(kinds))
    return 'not_admitted_unrecorded'


# ------------------------------------------------------------------ Kp nowcast (GFZ WDC)
def parse_kp_wdc(text: str, year: int, keep_before=DATA_CUTOFF):
    """[(interval_end_utc, kp or None)] using the AUR-049 local_trace.py decoding
    (symbol 99 -> missing; tens = integer part, units 0/3/7 -> o/+/-). Lines dated on or
    after keep_before are skipped without decoding their values."""
    out = []
    for line in text.splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        y, m, d = (int(line[j:j + 2]) for j in (0, 2, 4))
        need(2000 + y == year, 'nowcast year mismatch')
        day = datetime(year, m, d, tzinfo=UTC)
        if day >= keep_before:
            continue
        for i in range(8):
            symbol = int(line[12 + 2 * i:14 + 2 * i])
            if symbol == 99:
                val = None
            else:
                q, r = divmod(symbol, 10)
                need(r in (0, 3, 7), f'bad Kp symbol {symbol}')
                val = (q * 3 + {0: 0, 3: 1, 7: 2}[r]) / 3
            out.append((day + timedelta(minutes=180 * (i + 1)), val))
    return out


# ------------------------------------------------------------------ b3 loader (pinned, read-only)
def load_b3(verify=True):
    src = pinned_bytes(B3_PATH, verify)
    mod = types.ModuleType('b3')
    mod.__file__ = str(B3_PATH)
    sys.modules['b3'] = mod
    exec(compile(src.decode(), str(B3_PATH), 'exec'), mod.__dict__)
    return mod


def manifest_index(verify=True):
    rows = list(csv.DictReader(io.StringIO(pinned_bytes(MANIFEST, verify).decode())))
    return {r['path']: r for r in rows}
