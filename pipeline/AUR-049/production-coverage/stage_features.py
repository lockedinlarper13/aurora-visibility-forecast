"""Stage 3 (Aurora venv): full label-blind feature matrix on admitted inputs.

Every row is built by the pinned AUR-049 feature builder b3.row (protocol §3 timing rule):
  measured (OMNI 1-min, Kp nowcast): tag <= t (Kp interval end <= t - 60 min);
  GFS: init + 240 min <= t, newest complete cycle within 24 h, admitted messages only;
  geometry: precomputed in stage 2 at cell centre / 0 km / window midpoint.
Outputs (deterministic): features.parquet, provenance.parquet, cohort_source_diagnostic.csv,
missing_*.csv, summary.json.  Non-deterministic resource figures go to stderr only.
"""
import csv
import io
import json
import math
import resource
import sys
import time
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from importlib.metadata import version
from pathlib import Path

import numpy as np

import pc_common as pc

OMNI_VARS = {'bz': 'BZ_GSM', 'by': 'BY_GSM', 'b': 'F', 'speed': 'flow_speed', 'density': 'proton_density',
             'pressure': 'Pressure', 'ae': 'AE_INDEX', 'sym_h': 'SYM_H'}
OMNI_BASE = datetime(2020, 12, 1, tzinfo=UTC)
KP_YEARS = range(2020, 2026)
GEOMETRY = ('solar_elevation', 'moon_elevation', 'moon_illuminated_fraction', 'mlat', 'mlt')

GROUPS = {
    'kp_latest': ['kp'],
    'kp_history': ['kp_previous_1', 'kp_previous_2', 'kp_change'],
    'omni_solar_wind_latest': ['bz', 'b', 'speed', 'density', 'pressure'],
    'omni_indices_latest': ['ae', 'sym_h'],
    'omni_history': None,   # filled from b3 history names (all non-kp)
    'gfs_cloud': ['cloud_left', 'cloud_right'],
    'geometry_astronomical': ['solar_elevation', 'moon_elevation', 'moon_illuminated_fraction'],
    'geometry_geomagnetic': ['mlat', 'mlt'],
}
SUPER = {
    'space_weather_all': ['kp_latest', 'kp_history', 'omni_solar_wind_latest', 'omni_indices_latest', 'omni_history'],
    'space_weather_latest_only': ['kp_latest', 'omni_solar_wind_latest', 'omni_indices_latest'],
    'geometry_all': ['geometry_astronomical', 'geometry_geomagnetic'],
}


def months(start, stop):
    y, m = start.year, start.month
    while datetime(y, m, 1, tzinfo=UTC) < stop:
        yield datetime(y, m, 1, tzinfo=UTC)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


# ------------------------------------------------------------------ inputs
def load_kp(man):
    intervals, files = [], []
    for year in KP_YEARS:
        rel = f'raw/kp/Kp_nowcast/Kp_now{year}.wdc'
        raw = (pc.ROOT / rel).read_bytes()
        pc.need(pc.sha256_bytes(raw) == man[rel]['sha256'], f'Kp SHA-256 mismatch {rel}')
        intervals += pc.parse_kp_wdc(raw.decode('ascii'), year)
        files.append({'path': rel, 'sha256': man[rel]['sha256']})
    intervals.sort()
    ends = [e for e, _ in intervals]
    pc.need(len(ends) == len(set(ends)), 'duplicate Kp interval')
    pc.need(ends[-1] <= pc.DATA_CUTOFF, 'Kp after cutoff')
    return intervals, files


def load_omni(man, stop):
    import cdflib
    n_total = (stop - OMNI_BASE) // timedelta(minutes=1)
    arrays = {k: np.full(n_total, np.nan) for k in OMNI_VARS}
    files, meta = [], {}
    for ms in months(OMNI_BASE, stop):
        rel = f'raw/omni/{ms.year}/omni_hro_1min_{ms:%Y%m%d}_v01.cdf'
        path = pc.ROOT / rel
        pc.need(rel in man, f'OMNI file not in snapshot manifest: {rel}')
        pc.need(pc.sha256_file(path) == man[rel]['sha256'], f'OMNI SHA-256 mismatch {rel}')
        cdf = cdflib.CDF(str(path))
        nrec = cdf.varinq('Epoch').Last_Rec + 1
        nxt = datetime(ms.year + (ms.month == 12), ms.month % 12 + 1, 1, tzinfo=UTC)
        pc.need(nrec == (nxt - ms) // timedelta(minutes=1), f'OMNI record count {rel}')
        use = min(nrec, (stop - ms) // timedelta(minutes=1))     # never decode records dated >= stop
        ep = cdflib.cdfepoch.to_datetime(cdf.varget('Epoch', startrec=0, endrec=use - 1))
        expect = np.datetime64(ms.replace(tzinfo=None), 'ns') + np.arange(use) * np.timedelta64(1, 'm')
        pc.need(np.array_equal(np.asarray(ep).astype('datetime64[ns]'), expect), f'OMNI epoch grid {rel}')
        off = (ms - OMNI_BASE) // timedelta(minutes=1)
        for k, var in OMNI_VARS.items():
            v = np.asarray(cdf.varget(var, startrec=0, endrec=use - 1))
            att = cdf.varattsget(var)
            fill = np.asarray(att['FILLVAL']).astype(v.dtype)
            bad = (v == fill) | ~np.isfinite(v.astype(np.float64))
            vv = v.astype(np.float64)
            vv[bad] = np.nan
            arrays[k][off:off + use] = vv
            meta.setdefault(k, {'var': var, 'units': att.get('UNITS'), 'fill': float(np.asarray(att['FILLVAL']))})
        files.append({'path': rel, 'sha256': man[rel]['sha256'], 'records_used': int(use), 'records_in_file': int(nrec)})
    return arrays, files, meta


def decode_gfs(needed, admitted):
    """needed: key -> sorted list of grid indices. Returns (key, index) -> value."""
    import eccodes as e
    values, info = {}, {'messages_decoded': 0, 'bytes_hashed': 0, 'origins': defaultdict(int)}
    for key in sorted(needed):
        rec = admitted[key]
        raw = Path(rec['path']).read_bytes()
        pc.need(len(raw) == rec['bytes'] and pc.sha256_bytes(raw) == rec['sha256'], f'GFS bytes/hash mismatch {key}')
        pc.need(raw[:4] == b'GRIB' and raw[-4:] == b'7777' and raw[7] == 2
                and int.from_bytes(raw[8:16], 'big') == len(raw), f'GRIB framing {key}')
        init = pc.cycle_dt(key[0])
        valid = init + timedelta(hours=key[1])
        gid = e.codes_new_from_message(raw)
        try:
            ident = {k: e.codes_get(gid, k) for k in (
                'shortName', 'stepType', 'typeOfLevel', 'units', 'gridType', 'Ni', 'Nj',
                'iDirectionIncrementInDegrees', 'jDirectionIncrementInDegrees', 'latitudeOfFirstGridPointInDegrees',
                'longitudeOfFirstGridPointInDegrees', 'iScansNegatively', 'jScansPositively', 'dataDate', 'dataTime',
                'validityDate', 'validityTime', 'bitmapPresent')}
            expect = {'shortName': 'tcc', 'stepType': 'instant', 'typeOfLevel': 'atmosphere', 'units': '%',
                      'gridType': 'regular_ll', 'Ni': 1440, 'Nj': 721, 'iDirectionIncrementInDegrees': .25,
                      'jDirectionIncrementInDegrees': .25, 'latitudeOfFirstGridPointInDegrees': 90.0,
                      'longitudeOfFirstGridPointInDegrees': 0.0, 'iScansNegatively': 0, 'jScansPositively': 0,
                      'dataDate': int(init.strftime('%Y%m%d')), 'dataTime': init.hour * 100,
                      'validityDate': int(valid.strftime('%Y%m%d')), 'validityTime': valid.hour * 100,
                      'bitmapPresent': 0}
            pc.need(ident == expect, f'GRIB identity mismatch {key}: {ident}')
            arr = e.codes_get_values(gid)
            pc.need(arr.size == 1440 * 721, 'GRIB size')
            idx0 = needed[key][0]
            lat0, lon0 = 90 - (idx0 // 1440) * .25, (idx0 % 1440) * .25
            pt, = e.codes_grib_find_nearest(gid, lat0, lon0)
            pc.need(int(pt.index) == idx0 and float(pt.value) == float(arr[idx0]), f'nearest-point cross-check {key}')
            for i in needed[key]:
                v = float(arr[i])
                pc.need(math.isfinite(v) and 0 <= v <= 100, f'cloud out of range {key} {i}')
                values[(key, i)] = v
        finally:
            e.codes_release(gid)
        info['messages_decoded'] += 1
        info['bytes_hashed'] += len(raw)
        info['origins'][rec['origin']] += 1
    info['origins'] = dict(sorted(info['origins'].items()))
    return values, info


MINUTE = timedelta(minutes=1)


def omni_streams(omni, issue, base=OMNI_BASE, cutoff=pc.DATA_CUTOFF):
    """b3 streams for one issue time: minute tags (issue-181 min, issue+30 min], NaN -> None.
    Post-issue minutes are passed on purpose: the b3 builder must exclude them."""
    k_issue = (issue - base) // MINUTE
    lo_i, hi_i = k_issue - 181, k_issue + 30
    pc.need(lo_i >= 0 and base + hi_i * MINUTE < cutoff, 'OMNI slice bounds')
    tags = [base + j * MINUTE for j in range(lo_i, hi_i + 1)]
    return {name: [(tg, None if math.isnan(v) else float(v)) for tg, v in zip(tags, arr[lo_i:hi_i + 1].tolist())]
            for name, arr in omni.items()}


def kp_window(kp_all, kp_ends, issue):
    """Kp intervals with end in [issue-2 d, issue+6 h] (future intervals included on purpose)."""
    a, b = bisect_left(kp_ends, issue - timedelta(days=2)), bisect_right(kp_ends, issue + timedelta(hours=6))
    return kp_all[a:b]


def grid_index(lat_south, lon_west):
    lat, lon = lat_south + .5, (lon_west + .5) % 360
    j, i = (90 - lat) / .25, lon / .25
    assert j == int(j) and i == int(i)
    return int(j) * 1440 + int(i)


# ------------------------------------------------------------------ main
def main(work: Path, out: Path):
    t0 = time.perf_counter()
    stage_t = {}
    b3 = pc.load_b3()
    man = pc.manifest_index()
    cw = list(csv.DictReader((work / 'cellwindows.csv').open(newline='')))
    geo = {(r['window_start_utc'], int(r['cell_lat_south']), int(r['cell_lon_west'])): r
           for r in csv.DictReader((work / 'geometry.csv').open(newline=''))}
    pc.need(len(cw) == 16543 and len(geo) == len(cw), 'cell-window / geometry count mismatch')
    by_window = defaultdict(list)
    source_of = {}
    for r in cw:
        win = datetime.fromisoformat(r['window_start_utc']).astimezone(UTC)
        key = (win, int(r['cell_lat_south']), int(r['cell_lon_west']))
        by_window[win].append(key)
        source_of[key] = (r['cohort_source'], r['composition'])
    windows = sorted(by_window)
    pc.need(len(windows) == 6411 and windows[-1] < pc.DATA_CUTOFF, 'window set')

    t = time.perf_counter()
    kp_all, kp_files = load_kp(man)
    kp_ends = [e for e, _ in kp_all]
    stage_t['load_kp_s'] = time.perf_counter() - t
    t = time.perf_counter()
    omni, omni_files, omni_meta = load_omni(man, pc.DATA_CUTOFF)
    stage_t['load_omni_s'] = time.perf_counter() - t

    # GFS selection on admitted inputs only
    t = time.perf_counter()
    admitted, adm_info = pc.load_admitted_gfs()
    gaps = pc.load_recorded_gaps()
    selection, needed = {}, defaultdict(set)
    for win in windows:
        for lead in pc.LEADS:
            issue = win - timedelta(minutes=lead)
            opt = pc.select_cycle(win, issue, admitted)
            selection[(win, lead)] = opt
            if opt:
                for k in opt:
                    for (_, la, lo) in by_window[win]:
                        needed[k].add(grid_index(la, lo))
    needed = {k: sorted(v) for k, v in needed.items()}
    stage_t['gfs_select_s'] = time.perf_counter() - t
    t = time.perf_counter()
    cloud, gfs_info = decode_gfs(needed, admitted)
    stage_t['gfs_decode_s'] = time.perf_counter() - t

    # build rows through b3.row
    t = time.perf_counter()
    cols = defaultdict(list)
    prov = defaultdict(list)
    feature_order = None
    minute = timedelta(minutes=1)
    for lead in pc.LEADS:
        for win in windows:
            issue = win - timedelta(minutes=lead)
            streams = omni_streams(omni, issue)
            intervals = kp_window(kp_all, kp_ends, issue)
            opt = selection[(win, lead)]
            mid = win + timedelta(minutes=15)
            for key in by_window[win]:
                _, la, lo = key
                g = geo[(win.isoformat(), la, lo)]
                pc.need(g['midpoint_utc'] == mid.isoformat(), 'geometry midpoint mismatch')
                gvals = tuple(None if g[f] == '' else float(g[f]) for f in GEOMETRY)
                centre = (la + .5, lo + .5)

                def provider(c, h, tm, _gv=gvals, _c=centre, _m=mid):
                    pc.need((c, h, tm) == (_c, 0, _m), 'geometry routing mismatch')
                    return _gv
                cycles = {}
                if opt:
                    init = pc.cycle_dt(opt[0][0])
                    gi = grid_index(la, lo)
                    cycles[init] = {init + timedelta(hours=h): cloud[((c, h), gi)] for (c, h) in opt}
                rkey, latest, history, timing = b3.row((la, lo), win, lead, streams, intervals, cycles, provider)
                pc.need(rkey == ((la, lo), issue, win, lead), 'b3 key mismatch')
                # knowability assertions (protocol §3)
                pc.need(all(tg is None or tg <= issue for tg in timing['measured'].values()), 'measured tag > t')
                pc.need(all(s['last'] is None or s['last'] <= issue for s in timing['rolling'].values()), 'rolling tag > t')
                kpl = timing['kp']['latest']
                pc.need(kpl is None or kpl <= issue - timedelta(minutes=60), 'Kp interval end > t-60')
                if opt:
                    pc.need(timing['gfs'] is not None and timing['gfs']['init'] == init
                            and timing['gfs']['assumed_eligible_from'] <= issue, 'GFS selection/knowability')
                else:
                    pc.need(timing['gfs'] is None, 'GFS present without admitted cycle')
                pc.need(timing['geometry_midpoint'] == mid, 'geometry midpoint')
                if feature_order is None:
                    feature_order = (list(latest), list(history))
                    pc.need(not set(latest) & set(history), 'latest/history overlap')
                cols['window_start_utc'].append(win)
                cols['issue_utc'].append(issue)
                cols['lead_min'].append(lead)
                cols['cell_lat_south'].append(la)
                cols['cell_lon_west'].append(lo)
                for k2, v in latest.items():
                    cols[k2].append(v)
                for k2, v in history.items():
                    cols[k2].append(v)
                prov['window_start_utc'].append(win)
                prov['lead_min'].append(lead)
                prov['cell_lat_south'].append(la)
                prov['cell_lon_west'].append(lo)
                prov['gfs_init_utc'].append(timing['gfs']['init'] if timing['gfs'] else None)
                prov['gfs_valid_left_utc'].append(timing['gfs']['valid_endpoints'][0] if timing['gfs'] else None)
                prov['gfs_valid_right_utc'].append(timing['gfs']['valid_endpoints'][1] if timing['gfs'] else None)
                prov['gfs_missing_reason'].append(None if opt else pc.gfs_missing_reason(win, issue, admitted, gaps))
                prov['kp_latest_interval_end_utc'].append(kpl)
                meas = [tg for tg in timing['measured'].values() if tg is not None]
                prov['omni_latest_tag_max_utc'].append(max(meas) if meas else None)
    stage_t['rows_s'] = time.perf_counter() - t
    n = len(cols['lead_min'])
    pc.need(n == 82715, f'row count {n}')
    latest_names, history_names = feature_order
    value_latest = [k for k in latest_names if not k.endswith('_missing')]
    value_hist = [k for k in history_names if not k.endswith('_missing')]
    for k in value_latest + value_hist:     # b3 convention: <name>_missing is exactly value is None
        pc.need(all((v is None) == m for v, m in zip(cols[k], cols[k + '_missing'])), f'indicator mismatch {k}')

    # ---------------- write Parquet (deterministic)
    t = time.perf_counter()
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
    add('cell_lat_south', pa.int16(), cols['cell_lat_south'])
    add('cell_lon_west', pa.int16(), cols['cell_lon_west'])
    for k in value_latest + value_hist:
        add(k, pa.float64(), cols[k])
    for k in value_latest + value_hist:
        add(k + '_missing', pa.bool_(), cols[k + '_missing'])
    meta = {b'aur049.feature_sets': json.dumps({'latest_only': value_latest, 'history_additions': value_hist},
                                               separators=(',', ':')).encode(),
            b'aur049.scope': b'label-blind production coverage build; no outcome column; not a model input freeze'}
    table = pa.Table.from_arrays(arrays, schema=pa.schema(fields, metadata=meta))
    pc.need(pc.OUTCOME_COLUMN not in table.column_names and not pc.FORBIDDEN_COLUMNS & set(table.column_names) - set(GEOMETRY),
            'outcome/forbidden column in output')
    out.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, out / 'features.parquet', compression='zstd', compression_level=3,
                   use_dictionary=False, write_statistics=True, row_group_size=1 << 20)
    ptypes = {'window_start_utc': ts, 'lead_min': pa.int16(), 'cell_lat_south': pa.int16(), 'cell_lon_west': pa.int16(),
              'gfs_init_utc': ts, 'gfs_valid_left_utc': ts, 'gfs_valid_right_utc': ts, 'gfs_missing_reason': pa.string(),
              'kp_latest_interval_end_utc': ts, 'omni_latest_tag_max_utc': ts}
    ptable = pa.Table.from_arrays([pa.array(prov[k], type=ty) for k, ty in ptypes.items()], names=list(ptypes))
    pq.write_table(ptable, out / 'provenance.parquet', compression='zstd', compression_level=3,
                   use_dictionary=False, row_group_size=1 << 20)
    stage_t['write_s'] = time.perf_counter() - t

    # ---------------- missing-share tables (exact counts, shares as 6-dp percent)
    GROUPS['omni_history'] = [k for k in value_hist if not k.startswith('kp')]
    allg = {**{g: v for g, v in GROUPS.items()}, **{s: sum((GROUPS[g] for g in gs), []) for s, gs in SUPER.items()}}
    pc.need(sorted(sum((GROUPS[g] for g in GROUPS), [])) == sorted(value_latest + value_hist), 'groups do not partition features')
    years = [w.year for w in cols['window_start_utc']]
    leads = cols['lead_min']
    miss = {k: np.array(cols[k + '_missing'], dtype=bool) for k in value_latest + value_hist}
    gany = {g: np.logical_or.reduce([miss[f] for f in fs]) for g, fs in allg.items()}
    gall = {g: np.logical_and.reduce([miss[f] for f in fs]) for g, fs in allg.items()}
    yr, ld = np.array(years), np.array(leads)
    scopes = [('all', 'all', np.ones(n, bool))]
    scopes += [('lead', str(L), ld == L) for L in pc.LEADS]
    scopes += [('year', str(Y), yr == Y) for Y in sorted(set(years))]
    scopes += [('year_lead', f'{Y}|{L:03d}', (yr == Y) & (ld == L)) for Y in sorted(set(years)) for L in pc.LEADS]

    def pct(m, d):
        return f'{float(Fraction(int(m), int(d)) * 100):.4f}' if d else ''
    grows = []
    for g in allg:
        for sc, key, mask in scopes:
            d = int(mask.sum())
            grows.append([g, len(allg[g]), sc, key, d, int(gany[g][mask].sum()), pct(gany[g][mask].sum(), d),
                          int(gall[g][mask].sum()), pct(gall[g][mask].sum(), d)])
    frows = []
    for f in value_latest + value_hist:
        grp = next(g for g in GROUPS if f in GROUPS[g])
        for sc, key, mask in scopes:
            d = int(mask.sum())
            frows.append([f, grp, 'latest_only' if f in value_latest else 'history_addition', sc, key, d,
                          int(miss[f][mask].sum()), pct(miss[f][mask].sum(), d)])

    def write_csv(name, header, rows):
        buf = io.StringIO(newline='')
        w = csv.writer(buf, lineterminator='\n')
        w.writerow(header)
        w.writerows(rows)
        (out / name).write_text(buf.getvalue(), encoding='utf-8')
    write_csv('missing_by_group.csv', ['group', 'n_features', 'scope', 'key', 'rows', 'rows_any_feature_missing',
                                       'pct_any_missing', 'rows_all_features_missing', 'pct_all_missing'], grows)
    write_csv('missing_by_feature.csv', ['feature', 'group', 'model_set', 'scope', 'key', 'rows', 'missing_rows',
                                         'pct_missing'], frows)

    # GFS-cloud missing share by cohort source (diagnostic grouping only, never a feature)
    src = [source_of[(w, la, lo)] for w, la, lo in zip(cols['window_start_utc'], cols['cell_lat_south'], cols['cell_lon_west'])]
    gmiss = gany['gfs_cloud']
    srows, agg = [], defaultdict(lambda: [0, 0])
    for i in range(n):
        for sc, key in (('all', 'all'), ('lead', str(leads[i])), ('year', str(years[i]))):
            for grouping, label in (('binary', src[i][0]), ('composition', src[i][1])):
                c = agg[(grouping, sc, key, label)]
                c[0] += 1
                c[1] += int(gmiss[i])
    order = {'all': 0, 'lead': 1, 'year': 2}
    for (grouping, sc, key, label), (d, m) in sorted(agg.items(), key=lambda x: (x[0][0], order[x[0][1]], int(x[0][2]) if x[0][2].isdigit() else 0, x[0][3])):
        srows.append([grouping, sc, key, label, d, m, pct(m, d)])
    write_csv('gfs_missing_by_cohort_source.csv', ['grouping', 'scope', 'key', 'source', 'rows', 'gfs_missing_rows',
                                                   'pct_gfs_missing'], srows)
    reasons = defaultdict(int)
    for i in range(n):
        if gmiss[i]:
            reasons[(src[i][0], prov['gfs_missing_reason'][i])] += 1
    diff = {}
    for sc, key in [('all', 'all')] + [('lead', str(L)) for L in pc.LEADS]:
        a = agg[('binary', sc, key, 'added')]
        c = agg[('binary', sc, key, 'cleaned')]
        dpp = (Fraction(a[1], a[0]) - Fraction(c[1], c[0])) * 100
        diff[f'{sc}={key}'] = {'added_minus_cleaned_pp': f'{float(dpp):.4f}', 'exact': f'{dpp.numerator}/{dpp.denominator}',
                               'within_2pp': abs(dpp) <= 2}
    write_csv('cohort_source_diagnostic.csv', ['window_start_utc', 'cell_lat_south', 'cell_lon_west', 'cohort_source', 'composition'],
              [[k[0].isoformat(), k[1], k[2], *v] for k, v in sorted(source_of.items())])

    # ---------------- summary (deterministic content only)
    sel_counts = defaultdict(int)
    for (win, lead), opt in selection.items():
        sel_counts['covered' if opt else 'missing'] += 1
    summary = {
        'scope': 'AUR-049 B3 production coverage: label-blind feature build on admitted inputs. NOT B6 evidence beyond '
                 'coverage; NOT a model fit; no labels loaded.',
        'rows': {'total': n, 'per_lead': {str(L): int((ld == L).sum()) for L in pc.LEADS},
                 'per_year': {str(Y): int((yr == Y).sum()) for Y in sorted(set(years))},
                 'cell_windows': len(cw), 'windows': len(windows)},
        'feature_sets': {'latest_only': value_latest, 'history_additions': value_hist,
                         'n_latest_only': len(value_latest), 'n_history_additions': len(value_hist)},
        'groups': {g: allg[g] for g in allg},
        'gfs': {'delay_minutes': pc.DELAY, 'admitted_keys': len(admitted), 'admitted_manifests': adm_info,
                'window_lead_cases': dict(sel_counts), 'messages_decoded': gfs_info['messages_decoded'],
                'bytes_hashed': gfs_info['bytes_hashed'], 'decoded_by_admission_origin': gfs_info['origins'],
                'missing_rows_by_source_and_reason': {f'{s}|{r}': v for (s, r), v in sorted(reasons.items())},
                'source_balance_diagnostic': diff,
                'latest_valid_time_used': max(v for v in prov['gfs_valid_right_utc'] if v).isoformat(),
                'latest_init_used': max(v for v in prov['gfs_init_utc'] if v).isoformat()},
        'kp': {'files': kp_files, 'intervals_parsed': len(kp_all), 'last_interval_end_parsed': kp_all[-1][0].isoformat()},
        'omni': {'files': omni_files, 'fields': omni_meta, 'last_minute_loaded': (pc.DATA_CUTOFF - minute).isoformat()},
        'geometry': json.loads((work / 'geometry_info.json').read_text()),
        'cohort': json.loads((work / 'cohort_info.json').read_text()),
        'data_cutoff_exclusive_utc': pc.DATA_CUTOFF.isoformat(),
        'b3_sha256': pc.PINS[pc.B3_PATH],
        'runtime': {'python': sys.version.split()[0], 'numpy': np.__version__, 'pyarrow': version('pyarrow'),
                    'cdflib': version('cdflib'), 'eccodes': version('eccodes')},
        'outcome_column_loaded': False,
        'labels_module_imported': pc.labels_module_loaded(),
    }
    pc.need(not summary['labels_module_imported'], 'labels module imported')
    (out / 'summary.json').write_text(json.dumps(summary, indent=2, sort_keys=True, default=str) + '\n', encoding='utf-8')
    res = {'stage': 'features', 'wall_s': round(time.perf_counter() - t0, 3),
           'substages_s': {k: round(v, 3) for k, v in stage_t.items()},
           'peak_rss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    print(json.dumps(res), file=sys.stderr)


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
