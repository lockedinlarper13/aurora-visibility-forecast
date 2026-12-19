"""AUR-053 LABEL-BLIND variant feature builder (Aurora venv) for the sensitivities that need inputs
beyond the primary feature matrix: S1 (GFS delay 180/210), S5 (0.5° / 2° cells), S6 (definitive
Kp), S8 (full 2014-2025 period). Also rebuilds the primary configuration as a regression check
against the pinned AUR-049 production features.parquet.

Every row goes through the pinned AUR-049 b3.row (SHA 81dfea6b...) with the pinned production
adapters from AUR-049 production-coverage stage_features.py / pc_common.py (OMNI loader, GFS
admission manifests + decode with identity checks, Kp WDC parser). Only the configuration differs:
  --delay N       GFS availability delay in minutes (protocol 240; S1 uses 180 / 210)
  --kp KIND       nowcast (protocol) | definitive (S6)
  --omni-start D  first OMNI month loaded (2020-12-01 primary; 2014-07-01 for S8)
  --kp-years A-B  Kp years parsed (absent nowcast years are recorded, never substituted)
Geometry comes from a precomputed geometry CSV evaluated at the true cell centre.
Usage: python features.py CELLWINDOWS.csv GEOMETRY.csv OUTDIR [options]
"""
import argparse
import csv
import json
import math
import sys
import time
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

import common as c

pc = c.load_pinned_module(c.PC_DIR / 'pc_common.py', 'pc_common')
sf = c.load_pinned_module(c.PC_DIR / 'stage_features.py', 'stage_features')
GEOMETRY = ('solar_elevation', 'moon_elevation', 'moon_illuminated_fraction', 'mlat', 'mlt')


def grid_index_centre(lat_c, lon_c):
    """Nearest 0.25° GFS grid point for a centre that lies exactly on the 0.25° grid."""
    j, i = (90 - lat_c) / .25, (lon_c % 360) / .25
    c.need(j == int(j) and i == int(i), f'cell centre not on the 0.25° grid: {lat_c},{lon_c}')
    return int(j) * 1440 + int(i)


def load_kp(man, kind, years):
    intervals, files = [], []
    for year in years:
        rel = (f'raw/kp/Kp_nowcast/Kp_now{year}.wdc' if kind == 'nowcast' else f'raw/kp/Kp_definitive/Kp_def{year}.wdc')
        path = pc.ROOT / rel
        if rel not in man:
            files.append({'path': rel, 'status': 'absent_from_snapshot_manifest (missing, never substituted)'})
            continue
        raw = path.read_bytes()
        c.need(c.sha256_bytes(raw) == man[rel]['sha256'], f'Kp SHA-256 mismatch {rel}')
        intervals += pc.parse_kp_wdc(raw.decode('ascii'), year)       # lines >= 2025-08-03 skipped, not decoded
        files.append({'path': rel, 'sha256': man[rel]['sha256'], 'status': 'used'})
    intervals.sort()
    ends = [e for e, _ in intervals]
    c.need(len(ends) == len(set(ends)), 'duplicate Kp interval')
    c.need(not ends or ends[-1] <= pc.DATA_CUTOFF, 'Kp after cutoff')
    return intervals, files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cellwindows', type=Path)
    ap.add_argument('geometry', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--delay', type=int, default=240)
    ap.add_argument('--kp', choices=('nowcast', 'definitive'), default='nowcast')
    ap.add_argument('--omni-start', default='2020-12-01')
    ap.add_argument('--kp-years', default='2020-2025')
    a = ap.parse_args()
    t0 = time.perf_counter()
    b3 = pc.load_b3()
    man = pc.manifest_index()
    cw = list(csv.DictReader(a.cellwindows.open(newline='')))
    sizes = {float(r['cell_deg']) for r in cw}
    c.need(len(sizes) == 1, 'mixed grid sizes')
    size = sizes.pop()
    geo = {}
    for r in csv.DictReader(a.geometry.open(newline='')):
        if 'cell_i' in r:
            key = (r['window_start_utc'], int(r['cell_i']), int(r['cell_j']))
            c.need(float(r['cell_deg']) == size, 'geometry grid differs')
        else:                                   # AUR-049 production geometry.csv (1° grid)
            c.need(size == 1.0, 'production geometry is 1° only')
            key = (r['window_start_utc'], int(r['cell_lat_south']), int(r['cell_lon_west']))
        geo[key] = r
    by_window = defaultdict(list)
    for r in cw:
        win = datetime.fromisoformat(r['window_start_utc']).astimezone(UTC)
        by_window[win].append((int(r['cell_i']), int(r['cell_j'])))
    windows = sorted(by_window)
    c.need(windows[-1] < pc.DATA_CUTOFF, 'window after cutoff')

    y0, y1 = (int(x) for x in a.kp_years.split('-'))
    kp_all, kp_files = load_kp(man, a.kp, range(y0, y1 + 1))
    kp_ends = [e for e, _ in kp_all]
    sf.OMNI_BASE = datetime.fromisoformat(a.omni_start).replace(tzinfo=UTC)
    c.need(sf.OMNI_BASE <= windows[0] - timedelta(minutes=180 + 181), 'OMNI start too late for first issue time')
    omni, omni_files, omni_meta = sf.load_omni(man, pc.DATA_CUTOFF)
    t_load = time.perf_counter() - t0

    admitted, adm_info = pc.load_admitted_gfs()
    gaps = pc.load_recorded_gaps()
    selection, needed = {}, defaultdict(set)
    for win in windows:
        for lead in c.LEADS:
            issue = win - timedelta(minutes=lead)
            opt = pc.select_cycle(win, issue, admitted, a.delay)
            selection[(win, lead)] = opt
            if opt:
                for k in opt:
                    for (i, j) in by_window[win]:
                        needed[k].add(grid_index_centre(i * size + size / 2, j * size + size / 2))
    needed = {k: sorted(v) for k, v in needed.items()}
    cloud, gfs_info = sf.decode_gfs(needed, admitted)

    cols, prov = defaultdict(list), defaultdict(list)
    feature_order = None
    for lead in c.LEADS:
        for win in windows:
            issue = win - timedelta(minutes=lead)
            streams = sf.omni_streams(omni, issue, base=sf.OMNI_BASE, cutoff=pc.DATA_CUTOFF)
            intervals = sf.kp_window(kp_all, kp_ends, issue)
            opt = selection[(win, lead)]
            mid = win + timedelta(minutes=15)
            for (i, j) in by_window[win]:
                la, lo = i * size, j * size
                g = geo[(win.isoformat(), i, j)]
                c.need(g['midpoint_utc'] == mid.isoformat(), 'geometry midpoint mismatch')
                gvals = tuple(None if g[f] == '' else float(g[f]) for f in GEOMETRY)

                def provider(cc, h, tm, _gv=gvals, _c=(la + .5, lo + .5), _m=mid):
                    # b3.geometry routes (south-west + 0.5, 0 km, midpoint); values were evaluated
                    # at the true centre (south-west + size/2) in geometry_stage.py.
                    c.need((cc, h, tm) == (_c, 0, _m), 'geometry routing mismatch')
                    return _gv
                cycles = {}
                direct = None
                if opt:
                    init = pc.cycle_dt(opt[0][0])
                    gi = grid_index_centre(la + size / 2, lo + size / 2)
                    vals = [cloud[((cyc, h), gi)] for (cyc, h) in opt]
                    direct = (vals[0], vals[-1])        # exact hour: one endpoint, both columns equal
                    if a.delay == 240:
                        cycles[init] = {init + timedelta(hours=h): cloud[((cyc, h), gi)] for (cyc, h) in opt}
                rkey, latest, history, timing = b3.row((la, lo), win, lead, streams, intervals, cycles, provider)
                c.need(rkey == ((la, lo), issue, win, lead), 'b3 key mismatch')
                c.need(all(tg is None or tg <= issue for tg in timing['measured'].values()), 'measured tag > t')
                c.need(all(s['last'] is None or s['last'] <= issue for s in timing['rolling'].values()), 'rolling tag > t')
                kpl = timing['kp']['latest']
                c.need(kpl is None or kpl <= issue - timedelta(minutes=60), 'Kp interval end > t-60')
                if opt:
                    c.need(init + timedelta(minutes=a.delay) <= issue and issue - init <= timedelta(hours=24),
                           'GFS knowability under configured delay')
                    if a.delay == 240:
                        c.need(timing['gfs'] is not None and timing['gfs']['init'] == init, 'GFS selection')
                        c.need((latest['cloud_left'], latest['cloud_right']) == direct, 'b3 vs direct cloud')
                    else:
                        # b3.gfs hard-codes the 240-min rule, so for S1 the same-cycle endpoints selected
                        # by pc.select_cycle(delay) are inserted directly (identical endpoint logic).
                        c.need(timing['gfs'] is None, 'b3 GFS path must be unused for delay != 240')
                        for name, v in zip(('cloud_left', 'cloud_right'), direct):
                            latest[name] = v
                            latest[name + '_missing'] = False
                        timing['gfs'] = {'init': init}
                else:
                    c.need(timing['gfs'] is None, 'GFS present without admitted cycle')
                if feature_order is None:
                    feature_order = (list(latest), list(history))
                cols['window_start_utc'].append(win)
                cols['issue_utc'].append(issue)
                cols['lead_min'].append(lead)
                cols['cell_i'].append(i)
                cols['cell_j'].append(j)
                for k2, v in latest.items():
                    cols[k2].append(v)
                for k2, v in history.items():
                    cols[k2].append(v)
                prov['gfs_init_utc'].append(timing['gfs']['init'] if timing['gfs'] else None)
                prov['gfs_missing_reason'].append(None if opt else pc.gfs_missing_reason(win, issue, admitted, gaps)
                                                  if a.delay == 240 else ('no_admitted_cycle' if not opt else None))
                prov['kp_latest_interval_end_utc'].append(kpl)
    n = len(cols['lead_min'])
    latest_names, history_names = feature_order
    value_latest = [k for k in latest_names if not k.endswith('_missing')]
    value_hist = [k for k in history_names if not k.endswith('_missing')]
    for k in value_latest + value_hist:
        c.need(all((v is None) == m for v, m in zip(cols[k], cols[k + '_missing'])), f'indicator mismatch {k}')

    import pyarrow as pa
    import pyarrow.parquet as pq
    ts = pa.timestamp('s', tz='UTC')
    fields, arrays = [], []

    def add(name, typ, data):
        fields.append(pa.field(name, typ))
        arrays.append(pa.array(data, type=typ))
    add('window_start_utc', ts, cols['window_start_utc'])
    add('issue_utc', ts, cols['issue_utc'])
    add('lead_min', pa.int16(), cols['lead_min'])
    add('cell_i', pa.int32(), cols['cell_i'])
    add('cell_j', pa.int32(), cols['cell_j'])
    for k in value_latest + value_hist:
        add(k, pa.float64(), cols[k])
    for k in value_latest + value_hist:
        add(k + '_missing', pa.bool_(), cols[k + '_missing'])
    add('gfs_init_utc', ts, prov['gfs_init_utc'])
    add('kp_latest_interval_end_utc', ts, prov['kp_latest_interval_end_utc'])
    add('gfs_missing_reason', pa.string(), prov['gfs_missing_reason'])
    meta = {b'aur053.config': json.dumps({'delay': a.delay, 'kp': a.kp, 'omni_start': a.omni_start,
                                          'kp_years': a.kp_years, 'cell_deg': size}).encode(),
            b'aur053.feature_sets': json.dumps({'latest_only': value_latest, 'history_additions': value_hist}).encode()}
    table = pa.Table.from_arrays(arrays, schema=pa.schema(fields, metadata=meta))
    c.need(c.outcome_column() not in table.column_names, 'outcome column in output')
    a.out.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, a.out / 'features.parquet', compression='zstd', compression_level=3,
                   use_dictionary=False, write_statistics=True, row_group_size=1 << 20)
    miss = {k: int(np.sum(cols[k + '_missing'])) for k in value_latest + value_hist}
    summary = {'rows': n, 'cell_windows': len(cw), 'windows': len(windows), 'cell_deg': size,
               'config': {'delay': a.delay, 'kp': a.kp, 'omni_start': a.omni_start, 'kp_years': a.kp_years},
               'kp_files': kp_files, 'kp_intervals_parsed': len(kp_all),
               'omni_files': len(omni_files), 'omni_first_file': omni_files[0]['path'],
               'gfs': {'admitted_keys': len(admitted), 'admitted_manifests': adm_info,
                       'window_lead_cases_covered': sum(1 for v in selection.values() if v),
                       'window_lead_cases_missing': sum(1 for v in selection.values() if not v),
                       'messages_decoded': gfs_info['messages_decoded'], 'bytes_hashed': gfs_info['bytes_hashed']},
               'missing_rows_by_feature': miss,
               'inputs': {'cellwindows_sha256': c.sha256_file(a.cellwindows), 'geometry_sha256': c.sha256_file(a.geometry)},
               'labels_module_imported': c.labels_module_loaded(), 'wall_s': round(time.perf_counter() - t0, 1),
               'load_s': round(t_load, 1)}
    c.need(not summary['labels_module_imported'], 'labels module imported')
    (a.out / 'summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True, default=str) + '\n')
    print(json.dumps({k: summary[k] for k in ('rows', 'cell_windows', 'wall_s')}))


if __name__ == '__main__':
    sys.exit(main())
