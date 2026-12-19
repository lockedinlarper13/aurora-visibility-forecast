"""Stage 1 (Aurora venv): label-blind cohort -> cell-window list. Writes <out>/cellwindows.csv."""
import csv
import io
import json
import resource
import sys
import time
from collections import defaultdict
from pathlib import Path

import pc_common as pc


def main(out: Path):
    t0 = time.perf_counter()
    man = pc.manifest_index()
    for p in (pc.CLEAN, pc.TRANS):
        rel = str(p.relative_to(pc.ROOT))
        pc.need(man[rel]['sha256'] == pc.PINS[p], f'snapshot manifest pin mismatch {rel}')
    clean_rows, ci = pc.read_projected(pc.CLEAN, pc.CLEAN_FIELDS, pc.CLEAN_FIELDS)
    trans_rows, ti = pc.read_projected(pc.TRANS, pc.TRANS_FIELDS, pc.TRANS_FIELDS)
    comp, counts = pc.build_cohort(clean_rows, trans_rows)
    del clean_rows, trans_rows
    windows = defaultdict(int)
    for (w, _, _) in comp:
        windows[w] += 1
    pc.need((len(windows), len(comp), sum(counts.values())) == (6411, 16543, 21215), 'cohort differs from AUR-047 B2')
    b2 = {pc.utc(r['window']): int(r['cell_windows'])
          for r in csv.DictReader(io.StringIO(pc.pinned_bytes(pc.B2_WINDOWS).decode()))}
    pc.need(b2 == dict(windows), 'per-window counts differ from AUR-047 b2_windows.csv')
    pc.need(max(windows) < pc.DATA_CUTOFF, 'window after cutoff')
    buf = io.StringIO(newline='')
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['window_start_utc', 'cell_lat_south', 'cell_lon_west', 'cohort_source', 'composition'])
    for (win, la, lo), c in sorted(comp.items()):
        w.writerow([win.isoformat(), la, lo, pc.binary_source(c), pc.composition(c)])
    out.mkdir(parents=True, exist_ok=True)
    (out / 'cellwindows.csv').write_text(buf.getvalue(), encoding='utf-8')
    pc.need(not pc.labels_module_loaded(), 'labels module imported')
    info = {'inputs': [ci, ti], 'cohort': {'windows': len(windows), 'cell_windows': len(comp),
            'planned_rows': len(comp) * len(pc.LEADS), **counts}, 'outcome_column_loaded': False,
            'labels_module_imported': False}
    (out / 'cohort_info.json').write_text(json.dumps(info, indent=2, sort_keys=True) + '\n')
    res = {'stage': 'cohort', 'wall_s': round(time.perf_counter() - t0, 3),
           'peak_rss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    print(json.dumps(res), file=sys.stderr)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
