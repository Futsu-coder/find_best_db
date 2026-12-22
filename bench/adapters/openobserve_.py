"""OpenObserve (single node, local disk): HTTP API on port 5080, basic auth with the local test account.

- all 3 kinds are stored as *log* streams (logs, spans, metrics) so every DB gets the same flat rows;
  OpenObserve's own trace/metric streams expect OTLP shapes (noted in the report)
- ingest: /api/default/<stream>/_multi (NDJSON); `_timestamp` (µs, OpenObserve's time column) is added in front of
  each row by string slicing of the leading {"ts":<ns>, - no JSON parsing
- search: /api/default/_search with SQL + a time range (µs) = OpenObserve's partition pruning
- new rows sit in the ingester (WAL) first and are written as parquet + index files later
  (ZO_MAX_FILE_RETENTION_TIME, set to 60 s in docker-compose.yml); T10 and T13 first wait until every row is persisted
  (stream stats doc_num), untimed
- T13: DELETE .../data_by_time_range, whole hours only, done asynchronously by the compactor -> ⚠️ partial
"""
import os
import time

from .base import Adapter

HOUR = 3_600_000_000_000
BULK_ROWS = 50_000
STREAMS = ("logs", "spans", "metrics")


class OpenObserveAdapter(Adapter):
    name = "openobserve"
    base_url = "http://openobserve:5080"
    supports = {"T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "T12", "T13"}
    partial = {"T13"}
    notes = {"T4": "match_all(term) - full-text index on body (ZO_FEATURE_FULLTEXT_EXTRA_FIELDS=body)",
             "T13": "data_by_time_range: whole hours only, applied asynchronously by the compactor",
             "T10": "measured after every row was written from the WAL to parquet files"}
    index_notes = ("3 log streams (logs/spans/metrics); _timestamp (µs) from ts; full-text on body; "
                   "bloom filter on trace_id (ZO_BLOOM_FILTER_DEFAULT_FIELDS)")
    durability = "WAL on local disk, parquet files every 60 s (ZO_MAX_FILE_RETENTION_TIME=60)"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        lo, hi = self.q["all_range"]
        self.lo_us, self.hi_us = lo // 1000, hi // 1000 + 1

    def default_headers(self):
        import base64
        tok = base64.b64encode(b"bench@example.com:BenchPass123!").decode()
        return {"Authorization": f"Basic {tok}"}

    # ---------- helpers ----------
    def search(self, sql, start_us=None, end_us=None, size=100_000):
        body = {"query": {"sql": sql, "start_time": start_us or self.lo_us, "end_time": end_us or self.hi_us,
                          "from": 0, "size": size}}
        r = self.check(self.http.post(f"{self.base_url}/api/default/_search", json=body))
        return r.json()["hits"]

    @staticmethod
    def _s(v):
        return "'" + str(v).replace("'", "''") + "'"

    def _win(self, p):
        return p["start"] // 1000, p["end"] // 1000 + 1

    def ping(self):
        # empty DB: there is no stream to run SQL on yet, so "ready" = the authenticated API answers
        self.check(self.http.get(f"{self.base_url}/api/default/streams", params={"type": "logs"}))

    def server_version(self):
        # no version endpoint: use the image tag from docker/.env + the commit that /config reports
        tag = os.environ.get("OPENOBSERVE_IMAGE", "").rpartition(":")[2] or "?"
        try:
            commit = self.check(self.http.get(f"{self.base_url}/config")).json().get("commit_hash", "")[:7]
        except Exception:  # noqa: BLE001
            commit = ""
        return f"{tag} ({commit})" if commit else tag

    # ---------- ingest ----------
    def ingest_file(self, kind, rel):
        lines = self.read_lines(rel)
        for i in range(0, len(lines), BULK_ROWS):
            out = []
            for ln in lines[i:i + BULK_ROWS]:
                j = ln.index(b",")              # ln = {"ts":1767571200012034902,...
                out.append(b'{"_timestamp":' + ln[6:j - 3] + b"," + ln[1:])
            r = self.check(self.http.post(f"{self.base_url}/api/default/{kind}/_multi", data=b"\n".join(out)))
            st = r.json().get("status", [{}])[0]
            if st.get("failed"):
                raise RuntimeError(f"{st['failed']} rows rejected in {rel}: {str(st)[:300]}")

    def finish_ingest(self):
        self.check(self.http.put(f"{self.base_url}/node/flush"))

    def count(self, kind):
        h = self.search(f'SELECT count(*) AS c FROM "{kind}"', size=1)
        return int(h[0]["c"]) if h else 0

    def _stats(self):
        r = self.check(self.http.get(f"{self.base_url}/api/default/streams", params={"type": "logs"}))
        return {s["name"]: s["stats"] for s in r.json()["list"]}

    def _wait_persisted(self, timeout=900):
        """Wait until every row has left the WAL (stream stats are counted from the parquet files)."""
        self.check(self.http.put(f"{self.base_url}/node/flush"))
        want = {k: self.count(k) for k in STREAMS}
        deadline = time.time() + timeout
        while time.time() < deadline:
            st = self._stats()
            if all(st.get(k, {}).get("doc_num") == n for k, n in want.items()):
                return
            time.sleep(2)
        raise TimeoutError(f"rows still in the WAL after {timeout}s: want {want}, "
                           f"stats {{k: v.get('doc_num') for k, v in self._stats().items()}}")

    def prepare_storage(self):
        self._wait_persisted()

    def before_delete(self):
        self._wait_persisted()

    def storage_detail(self):
        mb = 1024 * 1024
        return {k: int((v.get("compressed_size", 0) + v.get("index_size", 0)) * mb)
                for k, v in self._stats().items() if k in STREAMS}

    # ---------- questions ----------
    def t3(self, p):
        a, b = self._win(p)
        h = self.search(f'SELECT ts FROM "logs" WHERE system = {self._s(p["system"])} AND service = {self._s(p["service"])} '
                        f'AND ts >= {int(p["start"])} AND ts < {int(p["end"])} ORDER BY ts DESC LIMIT 100', a, b, 100)
        return [r["ts"] for r in h]

    def t4(self, term):
        h = self.search(f'SELECT count(*) AS c FROM "logs" WHERE match_all({self._s(term)})', size=1)
        return int(h[0]["c"]) if h else 0

    def t5(self, p):
        a, b = self._win(p)
        h = self.search(f'SELECT ts / 60000000000 * 60000000000 AS m, count(*) AS c FROM "logs" '
                        f'WHERE system = {self._s(p["system"])} AND severity_number >= 17 '
                        f'AND ts >= {int(p["start"])} AND ts < {int(p["end"])} GROUP BY m ORDER BY m', a, b)
        return [[r["m"], r["c"]] for r in h]

    def t6(self, trace_id):
        h = self.search(f'SELECT span_id, parent_span_id, service, name, ts, duration FROM "spans" '
                        f'WHERE trace_id = {self._s(trace_id)}', size=10_000)
        return len(h)

    def t7(self, p):
        a, b = self._win(p)
        h = self.search(f'SELECT duration FROM "spans" WHERE system = {self._s(p["system"])} '
                        f'AND service = {self._s(p["service"])} AND ts >= {int(p["start"])} AND ts < {int(p["end"])} '
                        f'AND duration > {int(p["min_duration"])} ORDER BY duration DESC LIMIT 100', a, b, 100)
        return [r["duration"] for r in h]

    def t8(self, p):
        a, b = self._win(p)
        h = self.search(f'SELECT ts / 60000000000 * 60000000000 AS m, avg(value) AS v FROM "metrics" '
                        f'WHERE system = {self._s(p["system"])} AND service = {self._s(p["service"])} '
                        f'AND metric = {self._s(p["metric"])} AND ts >= {int(p["start"])} AND ts < {int(p["end"])} '
                        f'GROUP BY m ORDER BY m', a, b)
        return [[r["m"], r["v"]] for r in h]

    def t9(self, p):
        a, b = self._win(p)
        h = self.search(f'SELECT service, metric, avg(value) AS a, max(value) AS x FROM "metrics" '
                        f'WHERE system = {self._s(p["system"])} AND ts >= {int(p["start"])} AND ts < {int(p["end"])} '
                        f'GROUP BY service, metric ORDER BY service, metric', a, b)
        return [[r.get("service", ""), r["metric"], r["a"], r["x"]] for r in h]

    # ---------- T13 ----------
    def delete_before(self, cutoffs):
        for kind, cut in cutoffs.items():
            if cut is None:
                continue
            if cut % HOUR:
                raise RuntimeError(f"OpenObserve deletes whole hours only, but the {kind} cutoff is not on the hour "
                                   f"(the dataset covers less than ~2 hours - use size M or L)")
            lo = self.meta["time_range"][kind][0] // HOUR * HOUR
            if lo >= cut:
                continue
            self.check(self.http.delete(f"{self.base_url}/api/default/streams/{kind}/data_by_time_range",
                                        params={"start": lo // 1000, "end": cut // 1000}))
