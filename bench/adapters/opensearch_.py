import collections
import os
import time

import numpy as np
import pyarrow.compute as pc
from opensearchpy import OpenSearch, helpers

from .. import config
from .base import Adapter

HOST = os.environ.get("OS_HOST", "opensearch")
ISO = "%Y-%m-%dT%H:%M:%S"

BASE_SETTINGS = {"number_of_shards": 1, "number_of_replicas": 0, "refresh_interval": "-1"}
MAPPINGS = {
    "users": {"properties": {"id": {"type": "long"}, "name": {"type": "text"}, "country": {"type": "keyword"},
                             "created_at": {"type": "date"}}},
    "orders": {"properties": {"id": {"type": "long"}, "user_id": {"type": "long"}, "product_id": {"type": "long"},
                              "quantity": {"type": "integer"}, "amount": {"type": "double"},
                              "status": {"type": "keyword"}, "created_at": {"type": "date"}}},
    "products": {"properties": {
        "id": {"type": "long"}, "name": {"type": "text"}, "category": {"type": "keyword"},
        "price": {"type": "double"}, "description": {"type": "text"},
        "embedding": {"type": "knn_vector", "dimension": config.EMBED_DIM,
                      "method": {"name": "hnsw", "space_type": "cosinesimil", "engine": "lucene"}}}},
}


class OpenSearchAdapter(Adapter):
    name = "opensearch"
    supports = {"E3", "A1", "E1", "B1", "B2", "B3", "C1", "C2", "A2", "A3", "D1", "D2"}
    partial = {"B3", "A2", "A3"}
    notes = {"A1": "parallel_bulk 4 threads, refresh_interval=-1 while loading",
             "B3": "aggregations; q3 uses cardinality (approximate, not exact)",
             "B4": "OpenSearch has no JOIN",
             "C1": "match query (BM25)", "C2": "k-NN HNSW (Lucene engine, cosine)",
             "A2": "index one document at a time (refresh=false)"}
    durability = "default (translog durability=request, fsync on every request)"
    index_notes = "single shard, 0 replicas; keyword status, date created_at, text description, knn_vector HNSW"

    def _client(self):
        return OpenSearch(hosts=[{"host": HOST, "port": 9200}], use_ssl=False, timeout=600, pool_maxsize=64)

    def ping(self):
        c = self._client()
        h = c.cluster.health(request_timeout=2)
        if h["status"] not in ("green", "yellow"):
            raise RuntimeError(h["status"])

    def setup(self):
        self.client = self._client()

    def server_version(self):
        return "OpenSearch " + self.client.info()["version"]["number"]

    def new_handle(self):
        return self.client  # the client is thread-safe and has its own connection pool

    def close_handle(self, h):
        pass

    # ---------- A1 ----------
    def _actions(self, table):
        if table == "products":
            for b in self.batches(table, batch_size=2000):
                d = b.to_pydict()
                emb = np.asarray(b.column("embedding").flatten().to_numpy(zero_copy_only=False),
                                 dtype=np.float32).reshape(-1, config.EMBED_DIM)
                for i in range(len(d["id"])):
                    yield {"_index": table, "_id": d["id"][i],
                           "_source": {"id": d["id"][i], "name": d["name"][i], "category": d["category"][i],
                                       "price": d["price"][i], "description": d["description"][i],
                                       "embedding": emb[i].tolist()}}
        else:
            for b in self.batches(table, batch_size=50_000):
                d = b.to_pydict()
                d["created_at"] = pc.strftime(b.column("created_at"), format=ISO).to_pylist()
                keys = list(d.keys())
                for vals in zip(*[d[k] for k in keys]):
                    doc = dict(zip(keys, vals))
                    yield {"_index": table, "_id": doc["id"], "_source": doc}

    def load(self):
        c = self.client
        for t in ("users", "orders", "products"):
            if c.indices.exists(index=t):
                c.indices.delete(index=t)
            settings = dict(BASE_SETTINGS)
            if t == "products":
                settings["knn"] = True
            c.indices.create(index=t, body={"settings": {"index": settings}, "mappings": MAPPINGS[t]})
        t0 = time.perf_counter()
        for t in ("users", "orders", "products"):
            chunk = 500 if t == "products" else 5000
            collections.deque(helpers.parallel_bulk(c, self._actions(t), thread_count=4, chunk_size=chunk,
                                                    raise_on_error=True, request_timeout=600), maxlen=0)
        load_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        for t in ("users", "orders", "products"):
            c.indices.put_settings(index=t, body={"index": {"refresh_interval": "1s"}})
            c.indices.refresh(index=t)
        index_s = time.perf_counter() - t0
        return {"rows": self.total_rows(), "load_s": load_s, "index_s": index_s}

    def prepare_storage(self):
        self.client.indices.flush(index="users,orders,products")

    # ---------- reads ----------
    def point(self, h, id_):
        return h.get(index="orders", id=id_)

    def b2(self, h, p):
        r = h.search(index="orders", body={
            "size": 0, "track_total_hits": True,
            "query": {"bool": {"filter": [
                {"term": {"status": p["status"]}},
                {"range": {"created_at": {"gte": p["start"].replace(" ", "T"), "lt": p["end"].replace(" ", "T")}}}]}},
            "aggs": {"s": {"sum": {"field": "amount"}}}})
        return [(r["hits"]["total"]["value"], r["aggregations"]["s"]["value"])]

    def b3(self, h, name):
        if name == "q1_status":
            r = h.search(index="orders", body={"size": 0, "aggs": {"g": {"terms": {"field": "status", "size": 10},
                                                                         "aggs": {"s": {"sum": {"field": "amount"}}}}}})
            return [(b["key"], b["doc_count"], b["s"]["value"]) for b in r["aggregations"]["g"]["buckets"]]
        if name == "q2_month":
            r = h.search(index="orders", body={"size": 0, "aggs": {"g": {
                "date_histogram": {"field": "created_at", "calendar_interval": "month"},
                "aggs": {"s": {"sum": {"field": "amount"}}}}}})
            return [(b["key_as_string"][:7], b["s"]["value"]) for b in r["aggregations"]["g"]["buckets"]]
        if name == "q3_distinct_users":
            r = h.search(index="orders", body={"size": 0, "aggs": {
                "u": {"cardinality": {"field": "user_id", "precision_threshold": 40000}}}})
            return [(r["aggregations"]["u"]["value"],)]
        if name == "q4_top_products":
            r = h.search(index="orders", body={"size": 0, "aggs": {"g": {
                "terms": {"field": "product_id", "size": 10, "order": {"s": "desc"}},
                "aggs": {"s": {"sum": {"field": "amount"}}}}}})
            return [(b["key"], b["s"]["value"]) for b in r["aggregations"]["g"]["buckets"]]
        raise KeyError(name)

    def fts(self, h, term):
        r = h.search(index="products", body={"size": 10, "_source": False,
                                             "query": {"multi_match": {"query": term, "fields": ["name", "description"]}}})
        return [(int(x["_id"]),) for x in r["hits"]["hits"]]

    def knn(self, h, vec, k):
        r = h.search(index="products", body={"size": k, "_source": False,
                                             "query": {"knn": {"embedding": {"vector": vec, "k": k}}}})
        return [int(x["_id"]) for x in r["hits"]["hits"]]

    # ---------- writes ----------
    def insert(self, h, r):
        doc = dict(r)
        doc["created_at"] = r["created_at"].replace(" ", "T")
        h.index(index="orders", id=r["id"], body=doc)

    def update(self, h, id_):
        h.update(index="orders", id=id_, body={"doc": {"status": "cancelled"}})

    def delete(self, h, id_):
        h.delete(index="orders", id=id_)
