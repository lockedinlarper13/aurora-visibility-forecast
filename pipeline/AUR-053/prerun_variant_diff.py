"""Label-blind: how many rows differ between the primary-configuration build and each S1/S6 variant."""
import json
import pyarrow.parquet as pq
import common as c
base = pq.read_table(c.HERE / 'prerun/features/primary_regression/features.parquet').to_pydict()
out = {}
for name, cols in (('S1a_delay180', ['cloud_left', 'cloud_right', 'gfs_init_utc']), ('S1b_delay210', ['cloud_left', 'cloud_right', 'gfs_init_utc']),
                   ('S6_kp_definitive', ['kp', 'kp_previous_1', 'kp_previous_2', 'kp_change'])):
    v = pq.read_table(c.HERE / f'prerun/features/{name}/features.parquet').to_pydict()
    assert v['window_start_utc'] == base['window_start_utc'] and v['cell_i'] == base['cell_i'] and v['lead_min'] == base['lead_min']
    other = [k for k in v if k not in cols and not k.startswith(tuple(cols)) and k not in ('gfs_missing_reason',)]
    same_other = all(v[k] == base[k] or k.endswith('_utc') and k != 'issue_utc' for k in other)
    out[name] = {f'rows_differing_{k}': sum(a != b for a, b in zip(v[k], base[k])) for k in cols}
    out[name]['all_other_columns_identical'] = same_other
    out[name]['rows'] = len(v['lead_min'])
(c.HERE / 'prerun/variant_diff.json').write_text(json.dumps(out, indent=2, sort_keys=True) + '\n')
print(json.dumps(out, indent=1))
