"""Builds dataset S / M / L for round 2 from the converted RCAEval data, plus the questions and their answers.

Input : data/telemetry/converted/<system>/{logs,spans,metrics}.jsonl.gz   (tools/telemetry/convert_rcaeval.py)
Output: data/telemetry/<size>/
          logs/part-00000.jsonl.gz ...     CHUNK_ROWS rows per file, oldest first
          spans/part-*.jsonl.gz, metrics/part-*.jsonl.gz
          queries.json                     questions for T3-T9, T13 + the right answers (computed here with DuckDB)
          meta.json                        row counts, raw (uncompressed JSON) bytes for T10, ...

Every kind is sorted by time with a fixed tie-break, and size X takes the first N rows, so S is inside M and M inside L.
The sorted copy is kept in config.PREP_DB (a Docker volume when run by run\\prepare_data.ps1), so building the next size does not sort again.

Row format (flat, the same for every DB; "ts" is always the first field, Unix nanoseconds):
  logs    ts, system, service, severity_text, severity_number, body, level_source, case_id
  spans   ts (start), end_ts, duration, trace_id, span_id, parent_span_id, system, service, name, status, rpc_method, grpc_code, case_id
  metrics ts, system, service, metric, value, case_id
"""
import glob
import json
import os
import random
import shutil
import time
from datetime import datetime, timezone

import duckdb

from . import config

MIN = 60_000_000_000          # one minute in ns
HOUR = 60 * MIN

SOURCE = {   # kind -> (columns in the converted file, SELECT that flattens attrs, sort order)
    "logs": ({"ts": "BIGINT", "system": "VARCHAR", "service": "VARCHAR", "severity_text": "VARCHAR",
              "severity_number": "INTEGER", "body": "VARCHAR", "attrs": "JSON"},
             "ts, system, service, severity_text, severity_number, body, "
             "attrs->>'level_source' AS level_source, attrs->>'$.\"rcaeval.case\"' AS case_id",
             "ts, system, service, body"),
    "spans": ({"trace_id": "VARCHAR", "span_id": "VARCHAR", "parent_span_id": "VARCHAR", "system": "VARCHAR",
               "service": "VARCHAR", "name": "VARCHAR", "start": "BIGINT", "end": "BIGINT", "duration": "BIGINT",
               "status": "VARCHAR", "attrs": "JSON"},
              "start AS ts, \"end\" AS end_ts, duration, trace_id, span_id, NULLIF(parent_span_id, '') AS parent_span_id, "
              "system, service, name, status, attrs->>'$.\"rpc.method\"' AS rpc_method, "
              "TRY_CAST(attrs->>'$.\"rpc.grpc.status_code\"' AS INTEGER) AS grpc_code, "
              "attrs->>'$.\"rcaeval.case\"' AS case_id",
              "ts, trace_id, span_id"),
    "metrics": ({"ts": "BIGINT", "system": "VARCHAR", "service": "VARCHAR", "metric": "VARCHAR",
                 "value": "DOUBLE", "attrs": "JSON"},
                "ts, system, service, metric, value, attrs->>'$.\"rcaeval.case\"' AS case_id",
                "ts, system, service, metric"),
}
COLUMNS = {
    "logs": "ts, system, service, severity_text, severity_number, body, level_source, case_id",
    "spans": "ts, end_ts, duration, trace_id, span_id, parent_span_id, system, service, name, status, rpc_method, grpc_code, case_id",
    "metrics": "ts, system, service, metric, value, case_id",
}


def _log(msg):
    print(f"{datetime.now().strftime('%H:%M:%S')} {msg}", flush=True)


def _connect():
    os.makedirs(config.TELEMETRY_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(config.PREP_DB), exist_ok=True)
    con = duckdb.connect(config.PREP_DB)
    tmp = os.path.join(os.path.dirname(config.PREP_DB), "duckdb_tmp")
    os.makedirs(tmp, exist_ok=True)
    con.execute(f"SET temp_directory='{tmp}'")
    con.execute(f"SET memory_limit='{os.environ.get('BENCH_PREPARE_MEM', '4GB')}'")
    con.execute("SET preserve_insertion_order=true")
    return con


def _tables(con):
    return {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}


def _fingerprint(files):
    """Name, size and modified time of the converted files: changes when the converted data changes."""
    return json.dumps([[os.path.relpath(f, config.CONVERTED_DIR), os.path.getsize(f), int(os.path.getmtime(f))]
                       for f in files])


def _build_sorted(con, kind, rebuild):
    """<kind>_all = every converted row of this kind, sorted, with rn = 1..n.
    The sorted copy is kept for the next size; it is rebuilt when the converted files change."""
    name = f"{kind}_all"
    files = sorted(glob.glob(os.path.join(config.CONVERTED_DIR, "*", f"{kind}.jsonl.gz")))
    if not files:
        raise SystemExit(f"No {kind}.jsonl.gz under {config.CONVERTED_DIR} - run tools/telemetry/convert_rcaeval.py first")
    fp = _fingerprint(files)
    con.execute("CREATE TABLE IF NOT EXISTS sorted_from (kind VARCHAR PRIMARY KEY, fingerprint VARCHAR)")
    old = con.execute("SELECT fingerprint FROM sorted_from WHERE kind = ?", [kind]).fetchone()
    if name in _tables(con) and not rebuild:
        if old and old[0] == fp:
            return
        _log(f"converted {kind} files changed since the last sort - sorting again")
    cols, select, order = SOURCE[kind]
    col_map = "{" + ", ".join(f"'{k}': '{v}'" for k, v in cols.items()) + "}"
    flist = "[" + ", ".join(f"'{f}'" for f in files) + "]"
    _log(f"sorting all {kind} from {len(files)} file(s) ...")
    t = time.time()
    con.execute(f"DROP TABLE IF EXISTS {name}")
    con.execute(f"""
        CREATE TABLE {name} AS
        SELECT row_number() OVER (ORDER BY {order}) AS rn, *
        FROM (SELECT {select} FROM read_json({flist}, format='newline_delimited', columns={col_map}))
        ORDER BY rn""")
    n = con.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
    con.execute("INSERT OR REPLACE INTO sorted_from VALUES (?, ?)", [kind, fp])
    _log(f"  {kind}: {n:,} rows sorted in {time.time() - t:.0f}s")


def _rows(con, sql, params=None):
    return con.execute(sql, params or []).fetchall()


def generate(size, rebuild=False):
    want = config.SIZES[size]
    con = _connect()
    for kind in config.KINDS:
        _build_sorted(con, kind, rebuild)

    out = os.path.join(config.TELEMETRY_DIR, size)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    meta = {"size": size, "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "counts": {}, "wanted": want, "short": {}, "raw_bytes": {}, "files": {}, "time_range": {},
            "chunk_rows": config.CHUNK_ROWS, "source": _source_info()}

    for kind in config.KINDS:
        avail = con.execute(f"SELECT count(*) FROM {kind}_all").fetchone()[0]
        n = min(want[kind], avail)
        if n < want[kind]:
            meta["short"][kind] = f"wanted {want[kind]:,}, only {avail:,} rows available"
            _log(f"!! {kind}: only {avail:,} rows available (wanted {want[kind]:,}) - using all of them")
        con.execute(f"CREATE OR REPLACE TEMP VIEW {kind} AS SELECT {COLUMNS[kind]} FROM {kind}_all WHERE rn <= {n}")
        meta["counts"][kind] = n
        lo, hi = con.execute(f"SELECT min(ts), max(ts) FROM {kind}").fetchone()
        meta["time_range"][kind] = [lo, hi]
        meta["raw_bytes"][kind] = con.execute(
            f"SELECT sum(strlen(CAST(to_json(t) AS VARCHAR)) + 1) FROM {kind} t").fetchone()[0] or 0

        d = os.path.join(out, kind)
        os.makedirs(d)
        files = []
        t = time.time()
        for i, a in enumerate(range(0, n, config.CHUNK_ROWS)):
            b = min(a + config.CHUNK_ROWS, n)
            name = f"part-{i:05d}.jsonl.gz"
            con.execute(f"COPY (SELECT {COLUMNS[kind]} FROM {kind}_all WHERE rn > {a} AND rn <= {b} ORDER BY rn) "
                        f"TO '{os.path.join(d, name)}' (FORMAT json, COMPRESSION gzip)")
            files.append({"file": f"{kind}/{name}", "rows": b - a})
        meta["files"][kind] = files
        _log(f"{kind}: {n:,} rows -> {len(files)} file(s) in {time.time() - t:.0f}s")

    _log("computing questions and answers ...")
    q = make_queries(con, meta)
    with open(os.path.join(out, "queries.json"), "w", encoding="utf-8") as f:
        json.dump(q, f, ensure_ascii=False)
    with open(os.path.join(out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    con.close()
    _log(f"dataset {size} ready at {out}")


def _source_info():
    out = {}
    for p in sorted(glob.glob(os.path.join(config.CONVERTED_DIR, "*", "manifest.json"))):
        with open(p, encoding="utf-8") as f:
            m = json.load(f)
        out[m.get("system", os.path.basename(os.path.dirname(p)))] = {
            k: m.get(k) for k in ("source", "created", "cases", "max_cases", "max_rows", "base")}
    return out


# ------------------------------------------------------------------ questions + answers
def _pick(rng, items, k):
    items = list(items)
    return items if len(items) <= k else rng.sample(items, k)


def make_queries(con, meta):
    rng = random.Random(config.SEED)
    q = {"counts": meta["counts"], "time_range": meta["time_range"]}
    lo = min(r[0] for r in meta["time_range"].values() if r[0] is not None)
    hi = max(r[1] for r in meta["time_range"].values() if r[1] is not None)
    q["all_range"] = [lo, hi + 1]

    # T3: newest 100 logs of one service in a 10-minute window
    cand = _rows(con, f"""SELECT system, service, ts // {10 * MIN} AS w, count(*) AS c FROM logs
                          GROUP BY ALL HAVING c >= 100 ORDER BY ALL""")
    if not cand:
        cand = _rows(con, f"SELECT system, service, ts // {10 * MIN} AS w, count(*) FROM logs GROUP BY ALL ORDER BY ALL")
    q["t3"] = []
    for system, service, w, _ in _pick(rng, cand, 10):
        a, b = w * 10 * MIN, (w + 1) * 10 * MIN
        ans = [r[0] for r in _rows(con, """SELECT ts FROM logs WHERE system=? AND service=? AND ts>=? AND ts<?
                                           ORDER BY ts DESC LIMIT 100""", [system, service, a, b])]
        q["t3"].append({"system": system, "service": service, "start": a, "end": b, "answer": ans})

    # T4: full-text - whole word, case-insensitive (word = letters/digits, like ClickHouse hasToken)
    n = meta["counts"]["logs"]
    sample = _rows(con, f"""
        WITH s AS (SELECT list_distinct(regexp_split_to_array(lower(body), '[^a-z0-9]+')) AS toks
                   FROM logs USING SAMPLE reservoir(200000 ROWS) REPEATABLE (42))
        SELECT tok, count(*) AS c FROM (SELECT unnest(toks) AS tok FROM s)
        WHERE regexp_full_match(tok, '[a-z]{{5,20}}') GROUP BY tok ORDER BY tok""")
    total = min(n, 200_000)
    cand = [t for t, c in sample if 0.0002 * total <= c <= 0.05 * total]
    terms = [t for t in ("error", "timeout", "exception") if any(t == x for x, _ in sample)]
    terms += [t for t in _pick(rng, [c for c in cand if c not in terms], 10 - len(terms))]
    q["t4"] = []
    for term in terms:
        c = con.execute("SELECT count(*) FROM logs WHERE regexp_matches(lower(body), ?)",
                        [f"(^|[^a-z0-9]){term}([^a-z0-9]|$)"]).fetchone()[0]
        q["t4"].append({"term": term, "answer": c})

    # T5: error logs (severity >= 17) per minute, one question per system
    q["t5"] = []
    for (system,) in _rows(con, "SELECT DISTINCT system FROM logs ORDER BY 1"):
        ans = [list(r) for r in _rows(con, f"""SELECT ts // {MIN} * {MIN} AS m, count(*) FROM logs
                                               WHERE system=? AND severity_number >= 17 GROUP BY m ORDER BY m""", [system])]
        q["t5"].append({"system": system, "start": lo, "end": hi + 1, "answer": ans})

    # T6: open a trace - only traces with exactly one root and no repeated span_id (3.3.1 rule 2)
    good = _rows(con, """SELECT trace_id, count(*) FROM spans GROUP BY trace_id
                         HAVING count(*) FILTER (WHERE parent_span_id IS NULL) = 1
                            AND count(*) = count(DISTINCT span_id) ORDER BY trace_id""")
    q["t6"] = [{"trace_id": t, "answer": c} for t, c in _pick(rng, good, 1000)]

    # T7: slowest 100 spans of a service in a 30-minute window, above the service's p99 duration
    p99 = dict(_rows(con, "SELECT service, CAST(quantile_cont(duration, 0.99) AS BIGINT) FROM spans GROUP BY 1"))
    cand = _rows(con, f"""SELECT system, service, ts // {30 * MIN} AS w, count(*) AS c FROM spans
                          GROUP BY ALL HAVING c >= 100 ORDER BY ALL""")
    q["t7"] = []
    for system, service, w, _ in _pick(rng, cand, 10):
        a, b = w * 30 * MIN, (w + 1) * 30 * MIN
        thr = p99[service]
        ans = [r[0] for r in _rows(con, """SELECT duration FROM spans WHERE system=? AND service=? AND ts>=? AND ts<?
                                           AND duration > ? ORDER BY duration DESC LIMIT 100""",
                                   [system, service, a, b, thr])]
        q["t7"].append({"system": system, "service": service, "start": a, "end": b, "min_duration": thr, "answer": ans})

    # T8: one metric series, average per minute over 30 minutes
    cand = _rows(con, f"""SELECT system, service, metric, ts // {30 * MIN} AS w, count(*) AS c FROM metrics
                          GROUP BY ALL HAVING c >= 60 ORDER BY ALL""")
    q["t8"] = []
    for system, service, metric, w, _ in _pick(rng, cand, 10):
        a, b = w * 30 * MIN, (w + 1) * 30 * MIN
        ans = [list(r) for r in _rows(con, f"""SELECT ts // {MIN} * {MIN} AS m, avg(value) FROM metrics
                                               WHERE system=? AND service=? AND metric=? AND ts>=? AND ts<?
                                               GROUP BY m ORDER BY m""", [system, service, metric, a, b])]
        q["t8"].append({"system": system, "service": service, "metric": metric, "start": a, "end": b, "answer": ans})

    # T9: overview - avg and max of every series of one system in a 30-minute window
    cand = _rows(con, f"SELECT DISTINCT system, ts // {30 * MIN} AS w FROM metrics ORDER BY ALL")
    q["t9"] = []
    for system, w in _pick(rng, cand, 5):
        a, b = w * 30 * MIN, (w + 1) * 30 * MIN
        ans = [list(r) for r in _rows(con, """SELECT service, metric, avg(value), max(value) FROM metrics
                                              WHERE system=? AND ts>=? AND ts<? GROUP BY ALL ORDER BY ALL""",
                                      [system, a, b])]
        q["t9"].append({"system": system, "start": a, "end": b, "answer": ans})

    # T13: delete everything older than a cutoff - one cutoff PER KIND: the hour boundary inside that kind's own
    # time range that is nearest its middle. Each kind covers a different time span (same row count, different rows
    # per second), so one shared cutoff would delete all spans in size L and leave nothing to check.
    # On the hour, because some DBs can only drop whole hours (OpenObserve, ClickHouse partitions).
    # Only when the data does not cross any hour (size S) the cutoff falls back to the minute nearest the middle.
    cutoff, keep = {}, {}
    for kind in config.KINDS:
        klo, khi = meta["time_range"][kind]
        if klo is None:                       # no rows of this kind
            cutoff[kind], keep[kind] = None, 0
            continue
        mid = klo + (khi - klo) // 2
        first, last = klo // HOUR * HOUR + HOUR, khi // HOUR * HOUR     # hour boundaries in (klo, khi]
        if first <= last:
            c = min(max((mid + HOUR // 2) // HOUR * HOUR, first), last)
        else:
            c = mid // MIN * MIN
        cutoff[kind] = c
        keep[kind] = con.execute(f"SELECT count(*) FROM {kind} WHERE ts >= ?", [c]).fetchone()[0]

    # T2: re-ingest the oldest log files while T3 runs; rows at/after the logs cutoff stay after T13
    files = meta["files"]["logs"]
    k = max(1, round(len(files) * config.PARAMS["t2_fraction"]))
    t2_rows = sum(f["rows"] for f in files[:k])
    t2_after = 0 if cutoff["logs"] is None else con.execute(
        f"SELECT count(*) FROM logs_all WHERE rn <= {t2_rows} AND ts >= ?", [cutoff["logs"]]).fetchone()[0]
    keep["logs"] += t2_after
    q["t2"] = {"files": [f["file"] for f in files[:k]], "rows": t2_rows}
    q["t13"] = {"cutoff": cutoff, "answer": keep,
                "t2_logs_kept": t2_after,     # part of answer.logs; subtract it if T2 did not run
                "before": {kk: meta["counts"][kk] + (t2_rows if kk == "logs" else 0) for kk in config.KINDS}}
    return q
