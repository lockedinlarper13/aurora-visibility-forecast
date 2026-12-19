"""Isolated B3 timing demonstrator. Not a production archive adapter."""
from datetime import timedelta


def mins(n):
    return timedelta(minutes=n)


def measured(records, issue):
    return max(((tag, value) for tag, value in records
                if issue - mins(10) <= tag <= issue and value is not None),
               default=None, key=lambda pair: pair[0])


def kp(records, issue):
    return max(((end, value) for end, value in records
                if end <= issue - mins(60)), default=None, key=lambda pair: pair[0])


def gfs(cycles, issue, window_start):
    hour = window_start.replace(minute=0, second=0, microsecond=0)
    required = (hour, hour if hour == window_start else hour + mins(60))
    for init, fields in sorted(cycles.items(), reverse=True):
        if init + mins(240) <= issue and all(
            valid >= init and fields.get(valid) is not None for valid in required
        ):
            return init, tuple((valid, fields[valid]) for valid in required)
    return None


def geometry(cell, window_start, provider):
    lat, lon = cell
    return provider((lat + .5, lon + .5), 0, window_start + mins(15))


LATEST_MEASURED = ('bz', 'b', 'speed', 'density', 'pressure', 'ae', 'sym_h')
GEOMETRY = ('solar_elevation', 'moon_elevation', 'moon_illuminated_fraction', 'mlat', 'mlt')


def put(out, name, value):
    out[name] = value
    out[name + '_missing'] = value is None


def mean(values):
    return sum(values) / len(values)


def row(cell, window_start, lead, streams, intervals, cycles, provider):
    """Build one common key, shared features, history additions, and timing provenance."""
    import math

    if window_start.minute not in (0, 30) or window_start.second or window_start.microsecond:
        raise ValueError('window start must be on the UTC half-hour')
    issue = window_start - mins(lead)
    latest, history = {}, {}
    prov = {'issue': issue, 'measured': {}, 'rolling': {}, 'kp': {},
            'gfs': None, 'geometry_midpoint': window_start + mins(15)}
    for name in LATEST_MEASURED:
        found = measured(streams.get(name, ()), issue)
        put(latest, name, found[1] if found else None)
        prov['measured'][name] = found[0] if found else None

    latest_kp = kp(intervals, issue)
    put(latest, 'kp', latest_kp[1] if latest_kp else None)
    prov['kp']['latest'] = latest_kp[0] if latest_kp else None
    kp_by_end = dict(intervals)
    for step in (1, 2):
        name = f'kp_previous_{step}'
        end = latest_kp[0] - mins(180 * step) if latest_kp else None
        value = kp_by_end.get(end)
        put(history, name, value)
        prov['kp'][name] = end if value is not None else None
    prior = history['kp_previous_2']
    put(history, 'kp_change', latest_kp[1] - prior
        if latest_kp and latest_kp[1] is not None and prior is not None else None)

    cloud = gfs(cycles, issue, window_start)
    if cloud is None:
        put(latest, 'cloud_left', None)
        put(latest, 'cloud_right', None)
    else:
        init, endpoints = cloud
        for name, (_, value) in zip(('cloud_left', 'cloud_right'), endpoints, strict=True):
            put(latest, name, value)
        prov['gfs'] = {'init': init, 'assumed_eligible_from': init + mins(240),
                       'valid_endpoints': [tag for tag, _ in endpoints]}
    for name, value in zip(GEOMETRY, geometry(cell, window_start, provider), strict=True):
        put(latest, name, value)

    support = {}
    for name in (*LATEST_MEASURED, 'by'):
        support[name] = {}
        for tag, value in streams.get(name, ()):
            if issue - mins(180) < tag <= issue and not (tag.second or tag.microsecond) and value is not None:
                if tag in support[name] and support[name][tag] != value:
                    raise ValueError(f'conflicting fixture minute: {name} {tag}')
                support[name][tag] = value
    newell = {}
    for tag in support['by'].keys() & support['bz'].keys() & support['speed'].keys():
        by, bz, speed = (support[name][tag] for name in ('by', 'bz', 'speed'))
        transverse = math.hypot(by, bz)
        half_angle_sine = math.sqrt(max(0, (1 - bz / transverse) / 2)) if transverse else 0
        newell[tag] = speed ** (4 / 3) * transverse ** (2 / 3) * half_angle_sine ** (8 / 3)
    support['newell'] = newell

    def roll(out_name, src, span, reduce):
        tags = sorted(tag for tag in support[src] if issue - mins(span) < tag <= issue)
        put(history, out_name, reduce([support[src][tag] for tag in tags]) if len(tags) * 2 >= span else None)
        prov['rolling'][out_name] = {'count': len(tags), 'first': tags[0] if tags else None,
                                    'last': tags[-1] if tags else None}

    for span in (30, 60, 180):
        roll(f'bz_mean_{span}', 'bz', span, mean)
        roll(f'bz_min_{span}', 'bz', span, min)
        roll(f'southward_bz_{span}', 'bz', span, lambda xs: sum(max(-x, 0) for x in xs) / 60)
        for name in ('speed', 'density', 'pressure'):
            roll(f'{name}_mean_{span}', name, span, mean)
    for span in (60, 180):
        roll(f'newell_mean_{span}', 'newell', span, mean)
        roll(f'ae_max_{span}', 'ae', span, max)
        roll(f'sym_h_min_{span}', 'sym_h', span, min)
    return (cell, issue, window_start, lead), latest, history, prov
