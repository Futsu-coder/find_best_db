"""Shared interface for every DB.

Each adapter declares `supports` (the rounds it enters) and implements only those methods.
`handle` = one connection/client per thread (from new_handle()), so the concurrency rounds work.
"""
import os
import time

import pyarrow.parquet as pq


class Adapter:
    name = "base"
    embedded = False                 # True = runs inside the bench container (SQLite, DuckDB)
    supports = set()                 # rounds it enters, e.g. {"A1", "B1"}
    partial = set()                  # rounds it enters but that are not its strength / need an extension (the plan's ⚠️)
    notes = {}                       # extra note per round, e.g. {"C1": "uses FTS5"}
    durability = ""                  # disk-write settings (for the report)
    index_notes = ""                 # indexes created (for the report)
    point_key = "order_point_ids"    # id set used by B1/D1/D2
    update_key = "order_update_ids"
    delete_key = "order_delete_ids"
    b3_names = ["q1_status", "q2_month", "q3_distinct_users", "q4_top_products"]
    b4_names = ["j1_country", "j2_category", "j3_top_users_in_category"]

    def __init__(self, size, workdir, queries):
        self.size = size
        self.workdir = workdir
        self.q = queries
        self.counts = queries["counts"]

    # ---------- files ----------
    def path(self, table):
        return os.path.join(self.workdir, f"{table}.parquet")

    def batches(self, table, batch_size=100_000, columns=None):
        return pq.ParquetFile(self.path(table)).iter_batches(batch_size=batch_size, columns=columns)

    def total_rows(self, tables=("users", "products", "orders")):
        return sum(self.counts[t] for t in tables)

    # ---------- lifecycle ----------
    def wait_ready(self, timeout=600):
        """Server DBs: keep trying to connect until a simple query succeeds."""
        deadline = time.time() + timeout
        last = None
        while time.time() < deadline:
            try:
                self.ping()
                return
            except Exception as e:  # noqa: BLE001
                last = e
                time.sleep(0.05)
        raise TimeoutError(f"{self.name} not ready after {timeout}s: {last!r}")

    def ping(self):
        raise NotImplementedError

    def setup(self):
        """Prepare the connection after the DB is ready."""

    def load(self):
        """A1: load all data. Returns {"rows", "load_s", "index_s"}."""
        raise NotImplementedError

    def prepare_storage(self):
        """Before measuring E1, e.g. checkpoint/flush."""

    def storage_bytes(self):
        """E1 for embedded DBs (server DBs are measured with du by the PowerShell script)."""
        return None

    def cold_open(self):
        """E3 for embedded DBs: close, reopen, run the first query. Returns seconds."""
        raise NotImplementedError

    def server_version(self):
        return None

    def new_handle(self):
        raise NotImplementedError

    def close_handle(self, h):
        try:
            h.close()
        except Exception:  # noqa: BLE001
            pass

    def close(self):
        pass

    # ---------- operations ----------
    def point(self, h, id_):
        raise NotImplementedError

    def b2(self, h, p):
        raise NotImplementedError

    def b3(self, h, name):
        raise NotImplementedError

    def b4(self, h, name):
        raise NotImplementedError

    def fts(self, h, term):
        raise NotImplementedError

    def knn(self, h, vec, k):
        raise NotImplementedError

    def insert(self, h, row):
        raise NotImplementedError

    def update(self, h, id_):
        raise NotImplementedError

    def delete(self, h, id_):
        raise NotImplementedError

    # ---------- test data for the write rounds ----------
    def make_insert_row(self, new_id):
        """New orders row (A2/D2). Qdrant overrides this."""
        return {
            "id": new_id,
            "user_id": (new_id % self.counts["users"]) + 1,
            "product_id": (new_id % self.counts["products"]) + 1,
            "quantity": 1 + new_id % 5,
            "amount": round(10.0 + (new_id % 1000) / 10, 2),
            "status": "pending",
            "created_at": "2026-12-15 12:00:00",
        }

    def insert_id_base(self):
        return self.counts["orders"]
