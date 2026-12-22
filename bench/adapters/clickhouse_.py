"""ClickHouse: HTTP interface (port 8123), MergeTree tables with an OTel-style layout.

- ts stays Int64 nanoseconds (the same numbers every DB gets); CODEC(Delta, ZSTD) like the OTel exporter's DateTime64(9)
- PARTITION BY hour so T13 can drop whole partitions
- logs: token bloom filter on lower(body) for hasToken(); spans: bloom filter on trace_id
- ingest: the gzip data file is sent as is (INSERT ... FORMAT JSONEachRow, Content-Encoding: gzip), no parsing in Python
"""
from .base import Adapter

HOUR = 3_600_000_000_000
TABLES = {
    "logs": """
        CREATE TABLE logs (
            ts Int64 CODEC(Delta, ZSTD(1)),
            system LowCardinality(String),
            service LowCardinality(String),
            severity_text LowCardinality(String),
            severity_number UInt8,
            body String CODEC(ZSTD(1)),
            level_source LowCardinality(Nullable(String)),
            case_id LowCardinality(String),
            INDEX idx_body lower(body) TYPE tokenbf_v1(32768, 3, 0) GRANULARITY 1
        ) ENGINE = MergeTree
        PARTITION BY intDiv(ts, 3600000000000)
        ORDER BY (system, service, ts)""",
    "spans": """
        CREATE TABLE spans (
            ts Int64 CODEC(Delta, ZSTD(1)),
            end_ts Int64 CODEC(Delta, ZSTD(1)),
            duration Int64 CODEC(ZSTD(1)),
            trace_id String CODEC(ZSTD(1)),
            span_id String CODEC(ZSTD(1)),
            parent_span_id Nullable(String) CODEC(ZSTD(1)),
            system LowCardinality(String),
            service LowCardinality(String),
            name LowCardinality(String),
            status LowCardinality(String),
            rpc_method LowCardinality(Nullable(String)),
            grpc_code Nullable(Int32),
            case_id LowCardinality(String),
            INDEX idx_trace trace_id TYPE bloom_filter(0.001) GRANULARITY 1,
            INDEX idx_duration duration TYPE minmax GRANULARITY 1
        ) ENGINE = MergeTree
        PARTITION BY intDiv(ts, 3600000000000)
        ORDER BY (system, service, ts)""",
    "metrics": """
        CREATE TABLE metrics (
            ts Int64 CODEC(Delta, ZSTD(1)),
            system LowCardinality(String),
            service LowCardinality(String),
            metric LowCardinality(String),
            value Float64 CODEC(ZSTD(1)),
            case_id LowCardinality(String)
        ) ENGINE = MergeTree
        PARTITION BY intDiv(ts, 3600000000000)
        ORDER BY (system, service, metric, ts)""",
}


class ClickHouseAdapter(Adapter):
    name = "clickhouse"
    base_url = "http://clickhouse:8123/"
    supports = {"T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "T12", "T13"}
    notes = {"T4": "hasToken(lower(body), term) with a tokenbf_v1 skip index",
             "T13": "ALTER TABLE ... DROP PARTITION (hourly partitions)"}
    index_notes = ("MergeTree, PARTITION BY hour, ORDER BY (system, service[, metric], ts); "
                   "tokenbf_v1 on lower(body); bloom_filter on trace_id; minmax on duration")
    durability = "default (each INSERT is written to a new part on disk)"

    def _params(self, **extra):
        p = {"user": "bench", "password": "bench", "database": "bench",
             "output_format_json_quote_64bit_integers": "0", "default_format": "JSONCompact"}
        p.update(extra)
        return p

    def sql(self, query, **params):
        """Runs a query; {name:Type} placeholders are filled from params. Returns the rows (lists)."""
        extra = {f"param_{k}": v for k, v in params.items()}
        r = self.check(self.http.post(self.base_url, params=self._params(**extra), data=query.encode()))
        if not r.content.strip():
            return []
        return r.json()["data"]

    def ping(self):
        self.sql("SELECT 1")

    def server_version(self):
        return self.sql("SELECT version()")[0][0]

    def setup(self):
        for kind, ddl in TABLES.items():
            self.sql(f"DROP TABLE IF EXISTS {kind}")
            self.sql(ddl)

    # ---------- ingest ----------
    def ingest_file(self, kind, rel):
        params = self._params(query=f"INSERT INTO {kind} FORMAT JSONEachRow",
                              input_format_skip_unknown_fields="1")
        self.check(self.http.post(self.base_url, params=params, data=self.read_gz(rel),
                                  headers={"Content-Encoding": "gzip"}))

    def count(self, kind):
        return int(self.sql(f"SELECT count() FROM {kind}")[0][0])

    def storage_detail(self):
        rows = self.sql("SELECT table, sum(bytes_on_disk) FROM system.parts "
                        "WHERE active AND database = currentDatabase() GROUP BY table")
        return {t: int(b) for t, b in rows}

    # ---------- questions ----------
    def t3(self, p):
        rows = self.sql("SELECT ts FROM logs WHERE system = {s:String} AND service = {v:String} "
                        "AND ts >= {a:Int64} AND ts < {b:Int64} ORDER BY ts DESC LIMIT 100",
                        s=p["system"], v=p["service"], a=p["start"], b=p["end"])
        return [r[0] for r in rows]

    def t4(self, term):
        return int(self.sql("SELECT count() FROM logs WHERE hasToken(lower(body), {t:String})", t=term)[0][0])

    def t5(self, p):
        return self.sql("SELECT intDiv(ts, 60000000000) * 60000000000 AS m, count() FROM logs "
                        "WHERE system = {s:String} AND severity_number >= 17 AND ts >= {a:Int64} AND ts < {b:Int64} "
                        "GROUP BY m ORDER BY m", s=p["system"], a=p["start"], b=p["end"])

    def t6(self, trace_id):
        rows = self.sql("SELECT span_id, parent_span_id, service, name, ts, duration FROM spans "
                        "WHERE trace_id = {t:String}", t=trace_id)
        return len(rows)

    def t7(self, p):
        rows = self.sql("SELECT duration FROM spans WHERE system = {s:String} AND service = {v:String} "
                        "AND ts >= {a:Int64} AND ts < {b:Int64} AND duration > {d:Int64} "
                        "ORDER BY duration DESC LIMIT 100",
                        s=p["system"], v=p["service"], a=p["start"], b=p["end"], d=p["min_duration"])
        return [r[0] for r in rows]

    def t8(self, p):
        return self.sql("SELECT intDiv(ts, 60000000000) * 60000000000 AS m, avg(value) FROM metrics "
                        "WHERE system = {s:String} AND service = {v:String} AND metric = {n:String} "
                        "AND ts >= {a:Int64} AND ts < {b:Int64} GROUP BY m ORDER BY m",
                        s=p["system"], v=p["service"], n=p["metric"], a=p["start"], b=p["end"])

    def t9(self, p):
        return self.sql("SELECT service, metric, avg(value), max(value) FROM metrics "
                        "WHERE system = {s:String} AND ts >= {a:Int64} AND ts < {b:Int64} "
                        "GROUP BY service, metric ORDER BY service, metric",
                        s=p["system"], a=p["start"], b=p["end"])

    # ---------- T13 ----------
    def delete_before(self, cutoffs):
        for kind, cut in cutoffs.items():
            if cut is None:
                continue
            parts = self.sql("SELECT DISTINCT partition_id FROM system.parts "
                             "WHERE active AND database = currentDatabase() AND table = {t:String}", t=kind)
            for (pid,) in parts:
                if (int(pid) + 1) * HOUR <= cut:          # the whole hour is older than the cutoff
                    self.sql(f"ALTER TABLE {kind} DROP PARTITION ID '{pid}'")
            if cut % HOUR:                                # cutoff inside an hour (tiny datasets only)
                self.sql(f"ALTER TABLE {kind} DELETE WHERE ts < {int(cut)} SETTINGS mutations_sync = 2")
