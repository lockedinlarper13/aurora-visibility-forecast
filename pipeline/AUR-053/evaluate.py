"""AUR-053 evaluation: protocol §5 primary and secondary outcomes, computed by the fixture-tested
AUR-051 evaluator (evaluate_fixture.py, SHA dc3641f1..., loaded read-only by pin).

The only change is the input validator: AUR-051 accepts only `fixture:` IDs as a misuse guard; here a
real-data validator with the SAME checks (row type, lead set, unique case/lead, one block per case,
consistent outcome per case, probabilities in [0, 1]) accepts `cw:` case IDs and `blk:` block IDs.
All scoring, bootstrap (10,000 joint block draws, seed 20261206), reliability, calibration-slope,
AUC, counts and intersection code is the pinned AUR-051 code.
Standard library only.
"""
import sys
from pathlib import Path

import common as c

ev = c.load_pinned_module(c.PRE / 'AUR-051/evaluate_fixture.py', 'aur051_evaluate_fixture')
Row = ev.FixtureRow


CASE_NS, BLOCK_NS = 'cw:', 'blk:'      # tests switch these to 'fixture:' to rerun the AUR-051 suite


def _validated_real(rows):
    seen, blocks, outcomes = set(), {}, {}
    rows = tuple(rows)
    for r in rows:
        if type(r) is not Row:
            raise ValueError('expected evaluator row objects')
        for key, ns in ((r.case_id, CASE_NS), (r.block_id, BLOCK_NS)):
            if type(key) is not str or not key.startswith(ns) or not key[len(ns):].strip():
                raise ValueError('IDs must use the case/block namespaces')
        if type(r.lead) is not int or r.lead not in ev.LEADS:
            raise ValueError('unsupported lead')
        key = (r.case_id, r.lead)
        if key in seen:
            raise ValueError('duplicate case/lead')
        seen.add(key)
        if blocks.setdefault(r.case_id, r.block_id) != r.block_id:
            raise ValueError('case assigned to conflicting blocks')
        y = r.toy_outcome
        if y is not None:
            if type(y) is not int or y not in (0, 1):
                raise ValueError('outcome must be 0, 1, or None')
            if outcomes.setdefault(r.case_id, y) != y:
                raise ValueError('conflicting outcomes for a case')
        for p in (r.history, r.latest, r.climatology, r.geomagnetic):
            if p is not None and (type(p) not in (int, float) or not 0 <= p <= 1):
                raise ValueError('probabilities must be finite numbers in [0, 1] or None')
    return sorted(rows, key=lambda r: (r.lead, r.case_id))


ev._validated = _validated_real


def make_row(case_id, lead, block_id, y, p_hist, p_latest, p_clim, p_geo):
    return Row(case_id=case_id, lead=lead, block_id=block_id, toy_outcome=y, history=p_hist, latest=p_latest,
               climatology=p_clim, geomagnetic=p_geo)


def evaluate(rows):
    rep = ev.evaluate_fixture(rows)
    rep['scope'] = 'REAL development data (AUR-053); evaluator code = pinned AUR-051'
    return rep


def intersection_rows(rows):
    """Rows of cell-windows scored (issued + verified) at all five leads (protocol §5 secondary)."""
    scored = {}
    for r in rows:
        if r.history is not None and r.latest is not None and r.toy_outcome is not None:
            scored.setdefault(r.case_id, set()).add(r.lead)
    keep = {k for k, v in scored.items() if len(v) == len(ev.LEADS)}
    return [r for r in rows if r.case_id in keep]


if __name__ == '__main__':
    sys.exit('library module')
