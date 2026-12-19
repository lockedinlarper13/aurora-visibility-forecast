"""AUR-053 pre-run, LABEL-BLIND: cohort counts for every analysis variant, B2 reproduction checks,
block/fold assignment per cohort, and cell-window lists for the variant feature builds.
Writes prerun/cohorts/<name>_cellwindows.csv, prerun/cohorts/<name>_folds.json, prerun/cohort_counts.json.
"""
import csv
import io
import json
import sys
from pathlib import Path

import common as c

OUT = c.HERE / 'prerun'


def write_cellwindows(path, cws, size):
    buf = io.StringIO(newline='')
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['window_start_utc', 'cell_i', 'cell_j', 'cell_deg', 'cell_lat_south', 'cell_lon_west', 'n_reports'])
    for (win, i, j), rids in cws.items():
        w.writerow([win.isoformat(), i, j, repr(size), repr(i * size), repr(j * size), len(rids)])
    path.write_text(buf.getvalue(), encoding='utf-8')


def main():
    (OUT / 'cohorts').mkdir(parents=True, exist_ok=True)
    reports = c.load_reports()
    c.need(not c.labels_module_loaded(), 'labels module loaded in label-blind stage')
    summary = {'all_accepted_reports_full_snapshot': len(reports)}
    c.need(len(reports) == 28645, 'full snapshot accepted reports differ from B2 (28,645)')
    b2 = {c.utc(r['window']): r for r in csv.DictReader(io.StringIO(c.pinned_bytes(c.PRE / 'AUR-047/b2_windows.csv').decode()))}
    for name in c.COHORTS:
        cws, info = c.cohort(reports, name)
        size = c.COHORTS[name][3]
        bow, fob, folds = c.blocks_and_folds(cws)
        info['event_blocks'] = len(fob)
        info['folds'] = folds
        info['planned_rows'] = len(cws) * len(c.LEADS)
        if name == 'primary':
            c.need((info['reports'], info['windows'], info['cell_windows'], len(fob)) == (21215, 6411, 16543, 350),
                   'primary cohort differs from B2')
            for w, r in b2.items():
                c.need(bow[w] == int(r['block']) and fob[bow[w]] == int(r['fold']), f'block/fold differs from B2 at {w}')
            c.need(len(bow) == len(b2), 'window count vs B2')
            info['b2_reproduced'] = 'reports, windows, cell-windows, blocks and per-window block+fold identical to AUR-047 b2_windows.csv'
        if name == 'dedup':
            c.need(info['dedup_removed_reports'] == 106, 'dedup removal differs from B2 (106)')
        if name == 'full':
            dd, rem = c.dedup_added(reports)
            info['b2_full_dedup_check'] = rem
            c.need(rem == 139, 'full-snapshot dedup differs from B2 (139)')
        summary[name] = info
        write_cellwindows(OUT / 'cohorts' / f'{name}_cellwindows.csv', cws, size)
        ledger = {'block_of_window': {w.isoformat(): b for w, b in bow.items()}, 'fold_of_block': fob, 'folds': folds}
        (OUT / 'cohorts' / f'{name}_folds.json').write_text(json.dumps(ledger, indent=1, sort_keys=True) + '\n')
    # cell-window set relations (label-blind)
    prim = {(r[0]) for r in []}
    summary['labels_module_imported'] = c.labels_module_loaded()
    (OUT / 'cohort_counts.json').write_text(json.dumps(summary, indent=2, sort_keys=True, default=str) + '\n')
    print(json.dumps({k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != 'folds'})
                      for k, v in summary.items()}, indent=1, default=str))


if __name__ == '__main__':
    sys.exit(main())
