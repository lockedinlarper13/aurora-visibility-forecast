"""Number formatting and JSON-path resolution (production path).

Rounding: Decimal quantize with ROUND_HALF_EVEN on the exact binary value of the float.
The independent checker (verify_trace.py) uses str.format instead; both must agree.
Rounding precisions were fixed before any real result existed (see README, Decisions).
"""
from decimal import Decimal, ROUND_HALF_EVEN

RULES = {
    # kind: (decimals, scale, units, rule text)
    'brier': (4, 1, 'Brier score (probability^2)', '4 dp, half-even'),
    'delta': (5, 1, 'Brier difference (history - latest)', '5 dp, half-even'),
    'skill': (3, 1, 'Brier skill score (1 - BS/BS_ref)', '3 dp, half-even'),
    'calib': (2, 1, 'logit-scale coefficient', '2 dp, half-even'),
    'auc': (3, 1, 'ROC AUC (descriptive)', '3 dp, half-even'),
    'prob': (3, 1, 'probability', '3 dp, half-even'),
    'pct': (1, 100, 'percent of planned rows', 'x100, 1 dp, half-even'),
    'count': (0, 1, 'count', 'exact integer'),
}
NA = 'NA'


def fmt(value, kind):
    """Plain-text display string used in CSV and Markdown (ASCII hyphen-minus)."""
    if value is None:
        return NA
    decimals, scale, _, _ = RULES[kind]
    if kind == 'count':
        if type(value) is not int:
            raise TypeError(f'count must be int, got {value!r}')
        return str(value)
    q = (Decimal(value) * scale).quantize(Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_EVEN)
    if q.is_zero():
        q = abs(q)  # never print -0.000
    return f'{q:.{decimals}f}'


def tex(text):
    """LaTeX form of a display string: math minus; escape specials."""
    if text.startswith('-') and len(text) > 1 and (text[1].isdigit() or text[1] == '.'):
        return '$-$' + text[1:]
    out = text
    for a, b in (('\\', r'\textbackslash{}'), ('&', r'\&'), ('%', r'\%'), ('_', r'\_'),
                 ('#', r'\#'), ('$', r'\$'), ('~', r'\textasciitilde{}'), ('^', r'\^{}')):
        out = out.replace(a, b)
    return out


def resolve(obj, path):
    """Resolve 'a.b[2].c' against nested dicts/lists. Raises KeyError/IndexError."""
    cur = obj
    for part in path.split('.'):
        while '[' in part:
            head, rest = part.split('[', 1)
            if head:
                cur = cur[head]
            idx, part = rest.split(']', 1)
            cur = cur[int(idx)]
        if part:
            cur = cur[part]
    return cur
