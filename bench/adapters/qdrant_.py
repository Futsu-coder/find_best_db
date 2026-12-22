"""Qdrant = vector DB. Stores only products (vector + payload).
B1/D1/D2/A2/A3 use product ids (Qdrant has no orders table), so they cannot be compared directly with the other DBs.
"""
import os
import time

import numpy as np
from qdrant_client import QdrantClient, models

from .. import config
from .base import Adapter

HOST = os.environ.get("QDRANT_HOST", "qdrant")
COL = "products"


class QdrantAdapter(Adapter):
    name = "qdrant"
    supports = {"E3", "A1", "E1", "B1", "C1", "C2", "A2", "A3", "D1", "D2"}
    partial = {"A1", "B1", "C1", "A2", "A3", "D1", "D2"}
    notes = {"A1": "products only (vector + payload); users/orders not loaded",
             "B1": "retrieve a point by id from products (not orders)",
             "C1": "MatchText filter on a full-text payload index (no ranking)",
             "C2": "HNSW (cosine) - Qdrant's main strength",
             "A2": "upsert one new point at a time (wait=True)",
             "A3": "set_payload + delete point (wait=True)",
             "D2": "80% retrieve / 20% upsert on products"}
    durability = "default (WAL; wait=True waits until the change is applied)"
    index_notes = "HNSW cosine (default m=16, ef_construct=100), full-text payload index on description"
    point_key = "product_point_ids"
    update_key = "product_update_ids"
    delete_key = "product_delete_ids"

    def _client(self):
        return QdrantClient(host=HOST, port=6333, grpc_port=6334, prefer_grpc=True, timeout=600)

    def ping(self):
        self._client().get_collections()

    def setup(self):
        self.client = self._client()

    def server_version(self):
        try:
            import requests
            return "Qdrant " + requests.get(f"http://{HOST}:6333/", timeout=5).json().get("version", "?")
        except Exception:  # noqa: BLE001
            return "Qdrant"

    def new_handle(self):
        return self.client

    def close_handle(self, h):
        pass

    def total_rows(self, tables=("products",)):
        return super().total_rows(tables)

    def load(self):
        c = self.client
        if c.collection_exists(COL):
            c.delete_collection(COL)
        c.create_collection(COL, vectors_config=models.VectorParams(size=config.EMBED_DIM,
                                                                    distance=models.Distance.COSINE))
        t = time.perf_counter()
        for b in self.batches("products", batch_size=5000):
            d = b.to_pydict()
            emb = np.asarray(b.column("embedding").flatten().to_numpy(zero_copy_only=False),
                             dtype=np.float32).reshape(-1, config.EMBED_DIM)
            payload = [{"name": d["name"][i], "category": d["category"][i], "price": d["price"][i],
                        "description": d["description"][i]} for i in range(len(d["id"]))]
            c.upload_collection(COL, vectors=emb, payload=payload, ids=d["id"], batch_size=256, parallel=1, wait=True)
        load_s = time.perf_counter() - t
        t = time.perf_counter()
        c.create_payload_index(COL, field_name="description", wait=True,
                               field_schema=models.TextIndexParams(type=models.TextIndexType.TEXT,
                                                                   tokenizer=models.TokenizerType.WORD,
                                                                   lowercase=True, min_token_len=2))
        while c.get_collection(COL).status != models.CollectionStatus.GREEN:  # wait for HNSW to finish building
            time.sleep(0.2)
        index_s = time.perf_counter() - t
        return {"rows": self.total_rows(), "load_s": load_s, "index_s": index_s}

    # ---------- reads ----------
    def point(self, h, id_):
        return h.retrieve(COL, ids=[id_], with_payload=True)

    def fts(self, h, term):
        pts, _ = h.scroll(COL, limit=10, with_payload=False, scroll_filter=models.Filter(
            must=[models.FieldCondition(key="description", match=models.MatchText(text=term))]))
        return [(p.id,) for p in pts]

    def knn(self, h, vec, k):
        return [p.id for p in h.query_points(COL, query=vec, limit=k).points]

    # ---------- writes ----------
    def insert_id_base(self):
        return self.counts["products"]

    def make_insert_row(self, new_id):
        rng = np.random.default_rng(new_id)
        v = rng.normal(size=config.EMBED_DIM).astype(np.float32)
        v /= np.linalg.norm(v)
        return {"id": new_id, "vector": v.tolist(),
                "payload": {"name": f"new product {new_id}", "category": "New", "price": 9.99,
                            "description": "newly inserted product"}}

    def insert(self, h, r):
        h.upsert(COL, points=[models.PointStruct(id=r["id"], vector=r["vector"], payload=r["payload"])], wait=True)

    def update(self, h, id_):
        h.set_payload(COL, payload={"price": 1.0}, points=[id_], wait=True)

    def delete(self, h, id_):
        h.delete(COL, points_selector=models.PointIdsList(points=[id_]), wait=True)
