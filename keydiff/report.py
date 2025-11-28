from collections import Counter
import json
from decimal import (
    Decimal,
    InvalidOperation,
    localcontext,
    ROUND_UP,
    MAX_EMAX,
    MIN_EMIN,
    Overflow,
)
from .store import scratch, index, differences


def tolerance(specs):
    out = {}
    for value in specs:
        field, _, raw = value.rpartition("=")
        try:
            t = Decimal(raw)
        except InvalidOperation as e:
            raise ValueError("expected column=absolute_tolerance") from e
        if not field or field in out or not t.is_finite() or t < 0:
            raise ValueError("invalid or duplicate tolerance")
        out[field] = t
    return out


def near(a, b, epsilon):
    try:
        x, y = Decimal(a), Decimal(b)
        if not x.is_finite() or not y.is_finite():
            return False
        with localcontext() as ctx:
            # Keep the threshold exactly representable. Rounding the absolute
            # distance outward cannot move an over-limit value onto the boundary.
            ctx.prec = max(28, len(epsilon.as_tuple().digits))
            ctx.rounding = ROUND_UP
            ctx.Emax, ctx.Emin = MAX_EMAX, MIN_EMIN
            ctx.traps[Overflow] = False
            return (x - y).copy_abs() <= epsilon
    except InvalidOperation:
        return False


def report(before, after, keys, limits):
    with scratch() as db:
        h = index(db, "old", before, keys)
        if set(h) != set(index(db, "new", after, keys)):
            raise ValueError("columns changed")
        if set(limits) - set(h) or set(limits) & set(keys):
            raise ValueError("unknown or key column in tolerance")
        counts = Counter(added=0, removed=0, changed=0, suppressed_cells=0)
        columns = Counter()
        for k, a, b in differences(db):
            key = dict(zip(keys, json.loads(k)))
            if a is None or b is None:
                op = "added" if a is None else "removed"
                counts[op] += 1
                yield dict(key=key, op=op, row=a or b)
                continue
            delta = {}
            for field in sorted(h):
                if a[field] == b[field]:
                    continue
                if field in limits and near(a[field], b[field], limits[field]):
                    counts["suppressed_cells"] += 1
                    continue
                delta[field] = [a[field], b[field]]
                columns[field] += 1
            if delta:
                counts["changed"] += 1
                yield dict(key=key, op="changed", cells=delta)
        yield dict(op="summary", columns=dict(columns), **counts)
