"""Valkey = key-value in memory. Each row is a hash: o:<id>, u:<id>, p:<id> (product embeddings not stored)."""
import os
import time

import pyarrow.compute as pc
import valkey

from .base import Adapter

HOST = os.environ.get("VALKEY_HOST", "valkey")


class ValkeyAdapter(Adapter):
    name = "valkey"
    supports = {"E3", "A1", "E1", "B1", "A2", "A3", "D1", "D2"}
    partial = {"A1"}
    notes = {"A1": "pipelines of 10,000 commands; products without embeddings",
             "B2": "a key-value store cannot filter by range without its own secondary index",
             "C1": "needs the valkey-search module (not included in this round)",
             "C2": "needs the valkey-search module (not included in this round)"}
    durability = "appendonly yes, appendfsync everysec (may lose up to ~1 second of data)"
    index_notes = "key = <table>:<id> (hash)"
    PREFIX = {"users": "u", "products": "p", "orders": "o"}

    def _client(self):
        return valkey.Valkey(host=HOST, port=6379, socket_connect_timeout=2, socket_timeout=600)

    def ping(self):
        self._client().ping()

    def setup(self):
        self.pool = valkey.ConnectionPool(host=HOST, port=6379, max_connections=128)
        self.client = valkey.Valkey(connection_pool=self.pool)

    def server_version(self):
        info = self.client.info("server")
        return "Valkey " + str(info.get("valkey_version") or info.get("redis_version"))

    def new_handle(self):
        return valkey.Valkey(connection_pool=self.pool)

    def close_handle(self, h):
        pass

    def load(self):
        c = self.client
        c.flushall()
        t = time.perf_counter()
        for table, pre in self.PREFIX.items():
            cols = None if table != "products" else ["id", "name", "category", "price", "description"]
            for b in self.batches(table, batch_size=10_000, columns=cols):
                d = b.to_pydict()
                if "created_at" in d:
                    d["created_at"] = pc.strftime(b.column("created_at"), format="%Y-%m-%d %H:%M:%S").to_pylist()
                keys = list(d.keys())
                p = c.pipeline(transaction=False)
                for vals in zip(*[d[k] for k in keys]):
                    row = dict(zip(keys, vals))
                    p.hset(f"{pre}:{row['id']}", mapping={k: str(v) for k, v in row.items()})
                p.execute()
        load_s = time.perf_counter() - t
        return {"rows": self.total_rows(), "load_s": load_s, "index_s": 0.0,
                "details": {"used_memory_mb": round(c.info("memory")["used_memory"] / 1024 / 1024, 1)}}

    def prepare_storage(self):
        try:
            self.client.execute_command("BGREWRITEAOF")
        except valkey.ResponseError:
            pass  # a rewrite is already running - wait for it to finish
        time.sleep(1)
        while self.client.info("persistence").get("aof_rewrite_in_progress"):
            time.sleep(0.5)

    # ---------- ops ----------
    def point(self, h, id_):
        return h.hgetall(f"o:{id_}")

    def insert(self, h, r):
        h.hset(f"o:{r['id']}", mapping={k: str(v) for k, v in r.items()})

    def update(self, h, id_):
        h.hset(f"o:{id_}", "status", "cancelled")

    def delete(self, h, id_):
        h.delete(f"o:{id_}")
