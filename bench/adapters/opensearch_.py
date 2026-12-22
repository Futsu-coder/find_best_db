"""OpenSearch: REST API (port 9200), one index per kind, 1 shard / 0 replicas (single node).

- ts / end_ts / duration stay long (nanoseconds); minute buckets = histogram with interval 6e10
- body is a `text` field with a simple word analyzer (split on non-letters/digits, lower-case); other strings are `keyword`
- ingest: _bulk, a data file is split into requests of BULK_ROWS rows (one 200k-row request is too big for the heap);
  refresh is turned off during T1 and turned back on (1s) afterwards
- T13: _delete_by_query on a ts range
"""
import http.client
import json

from .base import Adapter

# _delete_by_query answers with one TASK_RESOURCE_USAGE header line per internal batch (hundreds on big deletes);
# Python's http.client refuses more than 100 header lines by default.
http.client._MAXHEADERS = max(http.client._MAXHEADERS, 1_000_000)

BULK_ROWS = 20_000
# A word = letters/digits, split on everything else, lower-cased (the same rule as the T4 answers and ClickHouse hasToken).
# The standard analyzer would keep e.g. "javax.net.ssl" as one word.
ANALYSIS = {"tokenizer": {"words": {"type": "pattern", "pattern": "[^A-Za-z0-9]+"}},
            "analyzer": {"words": {"type": "custom", "tokenizer": "words", "filter": ["lowercase"]}}}
KW = {"type": "keyword"}
LONG = {"type": "long"}
MAPPINGS = {
    "logs": {"ts": LONG, "system": KW, "service": KW, "severity_text": KW, "severity_number": {"type": "short"},
             "body": {"type": "text", "analyzer": "words"}, "level_source": KW, "case_id": KW},
    "spans": {"ts": LONG, "end_ts": LONG, "duration": LONG, "trace_id": KW, "span_id": KW, "parent_span_id": KW,
              "system": KW, "service": KW, "name": KW, "status": KW, "rpc_method": KW, "grpc_code": {"type": "integer"},
              "case_id": KW},
    "metrics": {"ts": LONG, "system": KW, "service": KW, "metric": KW, "value": {"type": "double"}, "case_id": KW},
}


class OpenSearchAdapter(Adapter):
    name = "opensearch"
    base_url = "http://opensearch:9200"
    supports = {"T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "T12", "T13"}
    notes = {"T4": "match query on a text field (pattern tokenizer [^A-Za-z0-9]+ + lowercase)",
             "T13": "_delete_by_query (deletes documents one by one, space is freed later by merges)"}
    index_notes = ("1 index per kind, 1 shard / 0 replicas; body = text (word analyzer), other strings = keyword, "
                   "ts/duration = long; refresh off during T1")
    durability = "default translog (fsync per request)"

    def default_headers(self):
        return {"Content-Type": "application/json"}

    def req(self, method, path, body=None, **kw):
        data = json.dumps(body) if isinstance(body, (dict, list)) else body
        r = self.check(self.http.request(method, self.base_url + path, data=data, **kw))
        return r.json() if r.content else None

    def ping(self):
        h = self.req("GET", "/_cluster/health")
        if h["status"] not in ("green", "yellow"):
            raise RuntimeError(f"cluster {h['status']}")

    def server_version(self):
        return self.req("GET", "/")["version"]["number"]

    def setup(self):
        for kind, props in MAPPINGS.items():
            self.http.delete(f"{self.base_url}/{kind}")
            self.req("PUT", f"/{kind}", {"settings": {"number_of_shards": 1, "number_of_replicas": 0,
                                                      "refresh_interval": "1s", "analysis": ANALYSIS},
                                         "mappings": {"dynamic": "strict", "properties": props}})

    # ---------- ingest ----------
    def begin_ingest(self):
        for kind in MAPPINGS:
            self.req("PUT", f"/{kind}/_settings", {"index": {"refresh_interval": "-1"}})

    def ingest_file(self, kind, rel):
        lines = self.read_lines(rel)
        for i in range(0, len(lines), BULK_ROWS):
            body = b"".join(b'{"index":{}}\n' + ln + b"\n" for ln in lines[i:i + BULK_ROWS])
            r = self.req("POST", f"/{kind}/_bulk", body, headers={"Content-Type": "application/x-ndjson"})
            if r.get("errors"):
                first = next((it["index"]["error"] for it in r["items"] if "error" in it["index"]), None)
                raise RuntimeError(f"bulk errors in {rel}: {json.dumps(first)[:400]}")

    def finish_ingest(self):
        for kind in MAPPINGS:
            self.req("PUT", f"/{kind}/_settings", {"index": {"refresh_interval": "1s"}})
        self.req("POST", "/_refresh")

    def count(self, kind):
        self.req("POST", f"/{kind}/_refresh")
        return self.req("GET", f"/{kind}/_count")["count"]

    def prepare_storage(self):
        self.req("POST", "/_flush")

    def storage_detail(self):
        st = self.req("GET", "/_stats/store")["indices"]
        return {k: v["primaries"]["store"]["size_in_bytes"] for k, v in st.items() if k in MAPPINGS}

    # ---------- questions ----------
    @staticmethod
    def _filter(**terms):
        return [{"term": {k: v}} for k, v in terms.items()]

    def _search(self, kind, body):
        return self.req("POST", f"/{kind}/_search", body)

    def t3(self, p):
        r = self._search("logs", {
            "size": 100, "_source": ["ts"], "sort": [{"ts": "desc"}],
            "query": {"bool": {"filter": self._filter(system=p["system"], service=p["service"])
                               + [{"range": {"ts": {"gte": p["start"], "lt": p["end"]}}}]}}})
        return [h["_source"]["ts"] for h in r["hits"]["hits"]]

    def t4(self, term):
        return self.req("POST", "/logs/_count", {"query": {"match": {"body": term}}})["count"]

    def t5(self, p):
        r = self._search("logs", {
            "size": 0, "query": {"bool": {"filter": self._filter(system=p["system"]) + [
                {"range": {"severity_number": {"gte": 17}}}, {"range": {"ts": {"gte": p["start"], "lt": p["end"]}}}]}},
            "aggs": {"m": {"histogram": {"field": "ts", "interval": 60_000_000_000, "min_doc_count": 1}}}})
        return [[int(b["key"]), b["doc_count"]] for b in r["aggregations"]["m"]["buckets"]]

    def t6(self, trace_id):
        r = self._search("spans", {
            "size": 10_000, "_source": ["span_id", "parent_span_id", "service", "name", "ts", "duration"],
            "query": {"bool": {"filter": self._filter(trace_id=trace_id)}}})
        return len(r["hits"]["hits"])

    def t7(self, p):
        r = self._search("spans", {
            "size": 100, "_source": ["duration"], "sort": [{"duration": "desc"}],
            "query": {"bool": {"filter": self._filter(system=p["system"], service=p["service"]) + [
                {"range": {"ts": {"gte": p["start"], "lt": p["end"]}}},
                {"range": {"duration": {"gt": p["min_duration"]}}}]}}})
        return [h["_source"]["duration"] for h in r["hits"]["hits"]]

    def t8(self, p):
        r = self._search("metrics", {
            "size": 0, "query": {"bool": {"filter": self._filter(system=p["system"], service=p["service"],
                                                                 metric=p["metric"])
                                          + [{"range": {"ts": {"gte": p["start"], "lt": p["end"]}}}]}},
            "aggs": {"m": {"histogram": {"field": "ts", "interval": 60_000_000_000, "min_doc_count": 1},
                           "aggs": {"v": {"avg": {"field": "value"}}}}}})
        return [[int(b["key"]), b["v"]["value"]] for b in r["aggregations"]["m"]["buckets"]]

    def t9(self, p):
        out, after = [], None
        while True:
            comp = {"size": 2000, "sources": [{"service": {"terms": {"field": "service"}}},
                                              {"metric": {"terms": {"field": "metric"}}}]}
            if after:
                comp["after"] = after
            r = self._search("metrics", {
                "size": 0, "query": {"bool": {"filter": self._filter(system=p["system"])
                                              + [{"range": {"ts": {"gte": p["start"], "lt": p["end"]}}}]}},
                "aggs": {"s": {"composite": comp, "aggs": {"avg": {"avg": {"field": "value"}},
                                                           "max": {"max": {"field": "value"}}}}}})
            agg = r["aggregations"]["s"]
            out += [[b["key"]["service"], b["key"]["metric"], b["avg"]["value"], b["max"]["value"]]
                    for b in agg["buckets"]]
            after = agg.get("after_key")
            if not agg["buckets"] or not after:
                break
        return sorted(out, key=lambda x: (x[0], x[1]))

    # ---------- T13 ----------
    def delete_before(self, cutoffs):
        for kind, cut in cutoffs.items():
            if cut is None:
                continue
            self.req("POST", f"/{kind}/_delete_by_query?refresh=true&conflicts=proceed&slices=auto",
                     {"query": {"range": {"ts": {"lt": cut}}}}, timeout=3600)
