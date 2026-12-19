"""Stage 2 (physical-geometry venv): deterministic geometry per cell-window.

Uses AUR-049/physical-geometry/geometry.py:Physical (pinned) with the pinned DE440s
ephemeris and aacgmv2 2.7.1 bundled IGRF-14 coefficients, evaluated at the cell centre,
0 km, window midpoint (window start + 15 min) per protocol §3 [A3]. No data input other
than the cell-window keys. Writes <out>/geometry.csv (repr floats, exact round-trip).
"""
import csv
import hashlib
import io
import json
import math
import os
import resource
import sys
import time
import types
from datetime import datetime, timedelta, UTC
from importlib.metadata import version
from pathlib import Path

GEO = Path('/Users/leo/Aurora_Prepublication/AUR-049/physical-geometry')
GEO_SHA = '6ebb815e78ead13218bcda8227ce6bcadcbda8558cc07eabed3108d2d772c254'
COEFF_MANIFEST_SHA = '6d37693c2603f665537b5dd14180a6f98ed05b1f4265f99c9900730c1a259049'
FIELDS = ('solar_elevation', 'moon_elevation', 'moon_illuminated_fraction', 'mlat', 'mlt')


def digest(p):
    with open(p, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def load_geometry():
    src = (GEO / 'geometry.py').read_bytes()
    assert hashlib.sha256(src).hexdigest() == GEO_SHA, 'geometry.py pin mismatch'
    mod = types.ModuleType('geometry')
    mod.__file__ = str(GEO / 'geometry.py')
    sys.modules['geometry'] = mod
    exec(compile(src.decode(), mod.__file__, 'exec'), mod.__dict__)
    assert all(digest(p) == h for p, h in mod.PINS.items()), 'physical input pin mismatch'
    coeff = Path(mod.aacgmv2.__file__).resolve().parent
    raw = (GEO / 'coefficients-sha256.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == COEFF_MANIFEST_SHA
    files = json.loads(raw)
    assert len(files) == 91 and all(digest(coeff / p) == h for p, h in files.items()), 'coefficient pin mismatch'
    assert os.environ['IGRF_COEFFS'] == str(coeff / 'magmodel_1590-2025.txt')
    assert os.environ['AACGM_v2_DAT_PREFIX'] == str(coeff / 'aacgm_coeffs/aacgm_coeffs-14-')
    packages = {n: version(n) for n in ('skyfield', 'aacgmv2', 'astral', 'jplephem', 'numpy', 'sgp4')}
    assert packages == dict(skyfield='1.54', aacgmv2='2.7.1', astral='3.2', jplephem='2.24', numpy='2.2.6', sgp4='2.25')
    assert tuple(mod.FIELDS) == FIELDS
    return mod, packages, len(files)


def main(work: Path):
    t0 = time.perf_counter()
    geo, packages, ncoeff = load_geometry()
    phys = geo.Physical()
    rows = list(csv.DictReader((work / 'cellwindows.csv').open(newline='')))
    assert set(rows[0]) >= {'window_start_utc', 'cell_lat_south', 'cell_lon_west'}
    buf = io.StringIO(newline='')
    w = csv.writer(buf, lineterminator='\n')
    w.writerow(['window_start_utc', 'cell_lat_south', 'cell_lon_west', 'midpoint_utc', *FIELDS])
    nonfinite = 0
    for r in rows:
        win = datetime.fromisoformat(r['window_start_utc']).astimezone(UTC)
        assert win.minute in (0, 30) and win.second == 0
        la, lo = int(r['cell_lat_south']), int(r['cell_lon_west'])
        mid = win + timedelta(minutes=15)
        vals = phys((la + .5, lo + .5), 0, mid)
        out = []
        for v in vals:
            if math.isfinite(v):
                out.append(repr(float(v)))
            else:
                out.append('')
                nonfinite += 1
        w.writerow([r['window_start_utc'], la, lo, mid.isoformat(), *out])
    (work / 'geometry.csv').write_text(buf.getvalue(), encoding='utf-8')
    info = {'provider': 'AUR-049/physical-geometry/geometry.py:Physical', 'provider_sha256': GEO_SHA,
            'ephemeris': 'de440s.bsp', 'ephemeris_sha256': geo.PINS[geo.EPH], 'packages': packages,
            'aacgm_igrf_model': 'IGRF-14 (aacgmv2 2.7.1 bundled; magmodel_1590-2025.txt)',
            'coefficient_files_verified': ncoeff, 'coefficient_manifest_sha256': COEFF_MANIFEST_SHA,
            'height_km': 0, 'evaluation_time': 'window start + 15 min (UTC)', 'cell_windows': len(rows),
            'nonfinite_values': nonfinite}
    (work / 'geometry_info.json').write_text(json.dumps(info, indent=2, sort_keys=True) + '\n')
    res = {'stage': 'geometry', 'wall_s': round(time.perf_counter() - t0, 3),
           'peak_rss_bytes': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    print(json.dumps(res), file=sys.stderr)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
