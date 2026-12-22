"""Timing helpers and statistics."""
import hashlib
import re
import statistics
import time
from datetime import date, datetime
from decimal import Decimal


def pct(values, p):
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * p / 100
    f = int(k)
    c = min(f + 1, len(s) - 1)
    return s[f] + (s[c] - s[f]) * (k - f)


def latency_stats(lat_s, wall_s):
    """lat_s = latency of each op (seconds), wall_s = wall-clock time of the round."""
    ms = [x * 1000 for x in lat_s]
    n = len(ms)
    return {
        "ops": n,
        "wall_s": round(wall_s, 3),
        "ops_per_sec": round(n / wall_s, 1) if wall_s > 0 else None,
        "p50_ms": _r(pct(ms, 50)),
        "p95_ms": _r(pct(ms, 95)),
        "p99_ms": _r(pct(ms, 99)),
        "mean_ms": _r(statistics.fmean(ms)) if ms else None,
    }


def time_ops(fn, items, budget_s):
    """Runs fn(item) one at a time until items run out or the time budget is used up."""
    lat = []
    errors = 0
    first_error = None
    t_start = time.perf_counter()
    for it in items:
        t = time.perf_counter()
        try:
            fn(it)
        except Exception as e:  # noqa: BLE001
            errors += 1
            first_error = first_error or repr(e)[:300]
            if errors >= 20 and errors > (len(lat) + 1) / 2:  # more than half failing = stop, no point continuing
                lat.append(time.perf_counter() - t)
                break
        lat.append(time.perf_counter() - t)
        if time.perf_counter() - t_start > budget_s:
            break
    wall = time.perf_counter() - t_start
    out = latency_stats(lat, wall)
    out["planned"] = len(items)
    out["errors"] = errors
    out["stopped_by_budget"] = len(lat) < len(items) and errors <= 20
    if first_error:
        out["first_error"] = first_error
    return out


def time_query(fn, repeats):
    """Runs once (first = cold for this query), then `repeats` more times (warm)."""
    t = time.perf_counter()
    res = fn()
    first = time.perf_counter() - t
    warm = []
    for _ in range(repeats):
        t = time.perf_counter()
        fn()
        warm.append(time.perf_counter() - t)
    wm = [x * 1000 for x in warm]
    return {
        "first_ms": _r(first * 1000),
        "median_ms": _r(statistics.median(wm)) if wm else _r(first * 1000),
        "p95_ms": _r(pct(wm, 95)) if wm else None,
        "min_ms": _r(min(wm)) if wm else None,
        "result": fingerprint(res),
    }


_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2})?.*)?$")


def _norm(v):
    if isinstance(v, float):
        return round(v, 2)
    if isinstance(v, Decimal):
        return round(float(v), 2)
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m")
    if isinstance(v, str) and _ISO_DATE.match(v):  # date that came back as text, e.g. from the REST API
        return v[:7]
    if isinstance(v, (list, tuple)):
        return tuple(_norm(x) for x in v)
    if isinstance(v, dict):
        return tuple((k, _norm(x)) for k, x in sorted(v.items()))
    return v


def fingerprint(res):
    """Short summary of a query result, used to check that every DB returns the same answer."""
    if res is None:
        return None
    if isinstance(res, (list, tuple)):
        rows = [_norm(r) for r in res]
        try:
            rows_sorted = sorted(rows, key=lambda r: str(r))
        except Exception:  # noqa: BLE001
            rows_sorted = rows
        h = hashlib.md5(str(rows_sorted).encode()).hexdigest()[:8]
        return {"rows": len(rows), "hash": h, "sample": str(rows_sorted[:2])[:160]}
    return {"value": str(_norm(res))[:160]}


def _r(x):
    return None if x is None else round(x, 3)
