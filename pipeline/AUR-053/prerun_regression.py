"""AUR-053 pre-run, label-blind regression check: the generalized variant builder (features.py) in the
PRIMARY configuration (1°, 240 min, nowcast Kp) must reproduce every value and indicator of the
pinned AUR-049 production features.parquet (SHA 3b26dc36...). Also: S8 full-period geometry for
2021+ cell-windows must equal the production geometry. Writes prerun/regression.json.
"""
import csv
import json
import math

import pyarrow.parquet as pq

import common as c


def main():
    c.pinned_bytes(c.PC_DIR / 'run1/features.parquet')
    prod = pq.read_table(c.PC_DIR / 'run1/features.parquet').to_pydict()
    new = pq.read_table(c.HERE / 'prerun/features/primary_regression/features.parquet').to_pydict()
    meta = json.loads(pq.read_table(c.PC_DIR / 'run1/features.parquet').schema.metadata[b'aur049.feature_sets'])
    names = meta['latest_only'] + meta['history_additions']
    key = lambda d, i, a, b: (d['window_start_utc'][i], d['lead_min'][i], d[a][i], d[b][i])
    pidx = {key(prod, i, 'cell_lat_south', 'cell_lon_west'): i for i in range(len(prod['lead_min']))}
    nidx = {key(new, i, 'cell_i', 'cell_j'): i for i in range(len(new['lead_min']))}
    c.need(set(pidx) == set(nidx) and len(pidx) == 82715, 'row keys differ')
    mism = {}
    for f in names + [n + '_missing' for n in names] + ['issue_utc']:
        bad = 0
        for k, i in pidx.items():
            a, b = prod[f][i], new[f][nidx[k]]
            same = (a is None and b is None) or (a is not None and b is not None and (a == b or (isinstance(a, float) and math.isnan(a) and math.isnan(b))))
            bad += not same
        if bad:
            mism[f] = bad
    geo_bad = 0
    pg = {(r['window_start_utc'], int(r['cell_lat_south']), int(r['cell_lon_west'])): r
          for r in csv.DictReader(c.pinned_bytes(c.PC_DIR / 'run1/work/geometry.csv').decode().splitlines())}
    n_cmp = 0
    for r in csv.DictReader((c.HERE / 'prerun/geometry/full_geometry.csv').open()):
        k = (r['window_start_utc'], int(r['cell_i']), int(r['cell_j']))
        if k in pg:
            n_cmp += 1
            geo_bad += any(pg[k][f] != r[f] for f in ('solar_elevation', 'moon_elevation', 'moon_illuminated_fraction', 'mlat', 'mlt', 'midpoint_utc'))
    out = {'rows_compared': len(pidx), 'columns_compared': len(names) * 2 + 1, 'mismatched_columns': mism,
           'features_identical': not mism, 'full_period_geometry_rows_compared_with_production': n_cmp,
           'full_period_geometry_mismatches': geo_bad}
    c.need(n_cmp == 16543, 'geometry overlap count')
    (c.HERE / 'prerun/regression.json').write_text(json.dumps(out, indent=2, sort_keys=True) + '\n')
    print(json.dumps(out))
    c.need(not mism and not geo_bad, 'REGRESSION FAILED')


if __name__ == '__main__':
    main()
