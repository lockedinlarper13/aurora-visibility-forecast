"""AUR-053 label-blind geometry stage (physical-geometry venv) for cohorts on any grid.

Reuses AUR-049 production-coverage stage_geometry.load_geometry (pinned) -> geometry.Physical
(Skyfield 1.54 + DE440s, aacgmv2 2.7.1 / IGRF-14), evaluated at the TRUE cell centre
(south-west corner + size/2), 0 km, window start + 15 min (protocol §3 [A3]).
Usage: python geometry_stage.py <cellwindows.csv> <out geometry.csv>
"""
import csv
import hashlib
import io
import json
import math
import sys
import types
from datetime import UTC, datetime, timedelta
from pathlib import Path

SG = Path('/Users/leo/Aurora_Prepublication/AUR-049/production-coverage/stage_geometry.py')
SG_SHA = 'c5932dca91523976273dd6705aea32370245c9054333b5abbb8e95b7bb56f962'
FIELDS = ('solar_elevation', 'moon_elevation', 'moon_illuminated_fraction', 'mlat', 'mlt')


def load_stage_geometry():
    src = SG.read_bytes()
    assert hashlib.sha256(src).hexdigest() == SG_SHA, 'stage_geometry.py pin mismatch'
    mod = types.ModuleType('stage_geometry')
    mod.__file__ = str(SG)
    exec(compile(src.decode(), str(SG), 'exec'), mod.__dict__)
    return mod


def main(cw_path: Path, out: Path):
    sg = load_stage_geometry()
    geo, packages, ncoeff = sg.load_geometry()
    phys = geo.Physical()
    rows = list(csv.DictReader(cw_path.open(newline='')))
    buf = io.StringIO(newline='')
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['window_start_utc', 'cell_i', 'cell_j', 'cell_deg', 'centre_lat', 'centre_lon', 'midpoint_utc', *FIELDS])
    nonfinite = 0
    for r in rows:
        win = datetime.fromisoformat(r['window_start_utc']).astimezone(UTC)
        assert win.minute in (0, 30) and win.second == 0
        i, j, size = int(r['cell_i']), int(r['cell_j']), float(r['cell_deg'])
        centre = (i * size + size / 2, j * size + size / 2)
        mid = win + timedelta(minutes=15)
        vals = phys(centre, 0, mid)
        out_vals = []
        for v in vals:
            if math.isfinite(v):
                out_vals.append(repr(float(v)))
            else:
                out_vals.append('')
                nonfinite += 1
        w.writerow([r['window_start_utc'], i, j, repr(size), repr(centre[0]), repr(centre[1]), mid.isoformat(), *out_vals])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(buf.getvalue(), encoding='utf-8')
    info = {'provider': 'AUR-049/physical-geometry/geometry.py:Physical via stage_geometry.load_geometry (pinned)',
            'stage_geometry_sha256': SG_SHA, 'packages': packages, 'coefficient_files_verified': ncoeff,
            'ephemeris_sha256': geo.PINS[geo.EPH], 'height_km': 0, 'evaluation_time': 'window start + 15 min (UTC)',
            'centre': 'south-west corner + cell_deg/2', 'cell_windows': len(rows), 'nonfinite_values': nonfinite,
            'input_cellwindows_sha256': hashlib.sha256(cw_path.read_bytes()).hexdigest()}
    out.with_suffix('.info.json').write_text(json.dumps(info, indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
