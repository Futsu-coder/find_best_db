"""GreptimeDB (standalone): HTTP API on port 4000.

- tables are created first (append mode, PRIMARY KEY = tags), then rows go in through /v1/ingest with a pipeline
  per kind that maps every JSON field to its column; the gzip data file is sent as is (Content-Encoding: gzip)
- logs.body has a FULLTEXT INDEX (case-insensitive); T4 = matches_term(lower(body), term)
  (matches_term alone is case-sensitive: 'error' would miss 'ERROR')
- spans.trace_id has a SKIPPING INDEX for T6
- T13: append-mode tables do not allow DELETE (checked on v1.3.3). GreptimeDB's way to drop old data is TTL, applied
  during compaction, so T13 sets ttl = now - cutoff on each table and forces flush + compaction by time window.
  Only whole time-window files are dropped -> works because the cutoffs are on the hour. Marked ⚠️ partial.
"""
import time

from .base import Adapter

HOUR_S = 3600
DDL = {
    "logs": """CREATE TABLE logs (
        "ts" TIMESTAMP(9) TIME INDEX,
        "system" STRING, "service" STRING,
        "severity_text" STRING, "severity_number" INT,
        "body" STRING FULLTEXT INDEX WITH (analyzer = 'English', case_sensitive = 'false'),
        "level_source" STRING, "case_id" STRING,
        PRIMARY KEY ("system", "service")
    ) WITH ('append_mode' = 'true')""",
    "spans": """CREATE TABLE spans (
        "ts" TIMESTAMP(9) TIME INDEX,
        "end_ts" BIGINT, "duration" BIGINT,
        "trace_id" STRING SKIPPING INDEX, "span_id" STRING, "parent_span_id" STRING,
        "system" STRING, "service" STRING, "name" STRING, "status" STRING,
        "rpc_method" STRING, "grpc_code" INT, "case_id" STRING,
        PRIMARY KEY ("system", "service")
    ) WITH ('append_mode' = 'true')""",
    "metrics": """CREATE TABLE metrics (
        "ts" TIMESTAMP(9) TIME INDEX,
        "system" STRING, "service" STRING, "metric" STRING,
        "value" DOUBLE, "case_id" STRING,
        PRIMARY KEY ("system", "service", "metric")
    ) WITH ('append_mode' = 'true')""",
}
PIPELINES = {
    "logs": """version: 2
processors: []
transform:
  - fields: [system, service]
    type: string
    index: tag
  - field: body
    type: string
    index: fulltext
  - fields: [severity_text, level_source, case_id]
    type: string
  - field: severity_number
    type: int32
  - field: ts
    type: epoch, ns
    index: timestamp
""",
    "spans": """version: 2
processors: []
transform:
  - fields: [system, service]
    type: string
    index: tag
  - field: trace_id
    type: string
    index: skipping
  - fields: [span_id, parent_span_id, name, status, rpc_method, case_id]
    type: string
  - fields: [end_ts, duration]
    type: int64
  - field: grpc_code
    type: int32
  - field: ts
    type: epoch, ns
    index: timestamp
""",
    "metrics": """version: 2
processors: []
transform:
  - fields: [system, service, metric]
    type: string
    index: tag
  - field: case_id
    type: string
  - field: value
    type: float64
  - field: ts
    type: epoch, ns
    index: timestamp
""",
}


class GreptimeDBAdapter(Adapter):
    name = "greptimedb"
    base_url = "http://greptimedb:4000"
    supports = {"T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "T12", "T13"}
    partial = {"T13"}
    notes = {"T4": "matches_term(lower(body), term) with a case-insensitive FULLTEXT INDEX",
             "T13": "append-mode tables cannot DELETE: TTL (= now - cutoff) + ADMIN flush/compact by time window"}
    index_notes = ("append-mode tables, PRIMARY KEY (system, service[, metric]), ts TIMESTAMP(9); "
                   "FULLTEXT INDEX on body (case-insensitive); SKIPPING INDEX on trace_id; ingest via /v1/ingest pipelines")
    durability = "default (WAL on local disk)"

    def sql(self, query):
        r = self.check(self.http.post(f"{self.base_url}/v1/sql", data={"sql": query}, params={"db": "public"}))
        out = r.json()["output"][0]
        return out["records"]["rows"] if "records" in out else out

    def ping(self):
        self.sql("SELECT 1")

    def server_version(self):
        return self.sql("SELECT version()")[0][0]

    def setup(self):
        for kind, ddl in DDL.items():
            self.sql(f"DROP TABLE IF EXISTS {kind}")
            self.sql(ddl)
            self.check(self.http.post(f"{self.base_url}/v1/pipelines/bench_{kind}", data=PIPELINES[kind],
                                      headers={"Content-Type": "application/x-yaml"}))

    # ---------- ingest ----------
    def ingest_file(self, kind, rel):
        self.check(self.http.post(f"{self.base_url}/v1/ingest",
                                  params={"db": "public", "table": kind, "pipeline_name": f"bench_{kind}"},
                                  data=self.read_gz(rel),
                                  headers={"Content-Type": "application/x-ndjson", "Content-Encoding": "gzip"}))

    def count(self, kind):
        return int(self.sql(f"SELECT count(*) FROM {kind}")[0][0])

    def prepare_storage(self):
        for kind in DDL:
            self.sql(f"ADMIN flush_table('{kind}')")

    def storage_detail(self):
        rows = self.sql("SELECT t.table_name, sum(r.sst_size) FROM information_schema.region_statistics r "
                        "JOIN information_schema.tables t ON r.table_id = t.table_id "
                        "WHERE t.table_schema = 'public' GROUP BY t.table_name")
        return {t: int(b) for t, b in rows if t in DDL}

    # ---------- questions ----------
    @staticmethod
    def _s(v):
        return "'" + str(v).replace("'", "''") + "'"

    def t3(self, p):
        rows = self.sql(f'SELECT "ts" FROM logs WHERE "system" = {self._s(p["system"])} '
                        f'AND "service" = {self._s(p["service"])} AND "ts" >= {int(p["start"])} AND "ts" < {int(p["end"])} '
                        f'ORDER BY "ts" DESC LIMIT 100')
        return [r[0] for r in rows]

    def t4(self, term):
        return int(self.sql(f'SELECT count(*) FROM logs WHERE matches_term(lower("body"), {self._s(term)})')[0][0])

    def t5(self, p):
        return self.sql(f'SELECT CAST("ts" AS BIGINT) / 60000000000 * 60000000000 AS m, count(*) FROM logs '
                        f'WHERE "system" = {self._s(p["system"])} AND "severity_number" >= 17 '
                        f'AND "ts" >= {int(p["start"])} AND "ts" < {int(p["end"])} GROUP BY m ORDER BY m')

    def t6(self, trace_id):
        rows = self.sql(f'SELECT "span_id", "parent_span_id", "service", "name", "ts", "duration" FROM spans '
                        f'WHERE "trace_id" = {self._s(trace_id)}')
        return len(rows)

    def t7(self, p):
        rows = self.sql(f'SELECT "duration" FROM spans WHERE "system" = {self._s(p["system"])} '
                        f'AND "service" = {self._s(p["service"])} AND "ts" >= {int(p["start"])} AND "ts" < {int(p["end"])} '
                        f'AND "duration" > {int(p["min_duration"])} ORDER BY "duration" DESC LIMIT 100')
        return [r[0] for r in rows]

    def t8(self, p):
        return self.sql(f'SELECT CAST("ts" AS BIGINT) / 60000000000 * 60000000000 AS m, avg("value") FROM metrics '
                        f'WHERE "system" = {self._s(p["system"])} AND "service" = {self._s(p["service"])} '
                        f'AND "metric" = {self._s(p["metric"])} AND "ts" >= {int(p["start"])} AND "ts" < {int(p["end"])} '
                        f'GROUP BY m ORDER BY m')

    def t9(self, p):
        return self.sql(f'SELECT "service", "metric", avg("value"), max("value") FROM metrics '
                        f'WHERE "system" = {self._s(p["system"])} AND "ts" >= {int(p["start"])} AND "ts" < {int(p["end"])} '
                        f'GROUP BY "service", "metric" ORDER BY "service", "metric"')

    # ---------- T13 ----------
    def delete_before(self, cutoffs):
        for kind, cut in cutoffs.items():
            if cut is None:
                continue
            cut_s = cut // 1_000_000_000
            ttl = int(time.time()) - cut_s          # rows older than (now - ttl) = older than the cutoff expire
            self.sql(f"ALTER TABLE {kind} SET 'ttl' = '{ttl}s'")
            self.sql(f"ADMIN flush_table('{kind}')")
            window = HOUR_S if cut_s % HOUR_S == 0 else 60   # files must not cross the cutoff
            self.sql(f"ADMIN compact_table('{kind}', 'strict_window', '{window}')")
