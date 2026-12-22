import os
import threading
import time
from datetime import datetime

import clickhouse_connect
import pyarrow as pa

from .. import config
from .base import Adapter

HOST = os.environ.get("CH_HOST", "clickhouse")

SCHEMA = [
    "DROP TABLE IF EXISTS users", "DROP TABLE IF EXISTS products", "DROP TABLE IF EXISTS orders",
    """CREATE TABLE users(id Int64, name String, country LowCardinality(String), created_at DateTime)
       ENGINE = MergeTree ORDER BY id""",
    """CREATE TABLE products(id Int64, name String, category LowCardinality(String), price Float64,
       description String, embedding Array(Float32)) ENGINE = MergeTree ORDER BY id""",
    """CREATE TABLE orders(id Int64, user_id Int64, product_id Int64, quantity Int32, amount Float64,
       status LowCardinality(String), created_at DateTime,
       INDEX idx_created created_at TYPE minmax GRANULARITY 4,
       INDEX idx_status status TYPE set(10) GRANULARITY 4) ENGINE = MergeTree ORDER BY id""",
]
COLS = ["id", "user_id", "product_id", "quantity", "amount", "status", "created_at"]


class ClickHouseAdapter(Adapter):
    name = "clickhouse"
    supports = {"E3", "A1", "E1", "B1", "B2", "B3", "B4", "C1", "C2", "A2", "A3", "D1", "D2"}
    partial = {"A2", "A3", "C1", "C2"}
    notes = {"A1": "insert_arrow in batches of 100,000 rows",
             "A2": "one INSERT per row (not ClickHouse's style - it prefers batches)",
             "A3": "ALTER TABLE UPDATE (mutations_sync=1) + lightweight DELETE",
             "C1": "hasToken() without a text index (scans the column)",
             "C2": "cosineDistance() brute force (exact)"}
    durability = "default (fsync_after_insert=0 - does not fsync after each insert)"
    index_notes = "ORDER BY id, skip index minmax(created_at), set(status)"

    def _client(self):
        return clickhouse_connect.get_client(host=HOST, port=8123, username="bench", password="bench",
                                             database="bench", connect_timeout=2, send_receive_timeout=600)

    def ping(self):
        self._client().command("SELECT 1")

    def setup(self):
        self.client = self._client()
        self._local = threading.local()

    def server_version(self):
        return "ClickHouse " + str(self.client.command("SELECT version()"))

    def new_handle(self):
        return self._client()

    def close(self):
        self.client.close()

    def load(self):
        c = self.client
        for s in SCHEMA:
            c.command(s)
        t = time.perf_counter()
        for table in ("users", "orders"):
            for b in self.batches(table):
                c.insert_arrow(table, pa.Table.from_batches([b]))
        for b in self.batches("products", batch_size=10_000):
            tbl = pa.Table.from_batches([b])
            i = tbl.schema.get_field_index("embedding")
            tbl = tbl.set_column(i, "embedding", tbl.column("embedding").cast(pa.list_(pa.float32())))
            c.insert_arrow("products", tbl)
        load_s = time.perf_counter() - t
        t = time.perf_counter()
        for table in ("users", "products", "orders"):
            c.command(f"OPTIMIZE TABLE {table} FINAL")
        index_s = time.perf_counter() - t
        return {"rows": self.total_rows(), "load_s": load_s, "index_s": index_s,
                "details": {"index_s_means": "OPTIMIZE FINAL (merges parts; ClickHouse builds indexes while inserting)"}}

    # ---------- reads ----------
    def point(self, h, id_):
        return h.query("SELECT * FROM orders WHERE id = {id:Int64}", parameters={"id": id_}).result_rows

    def b2(self, h, p):
        return h.query("SELECT COUNT(*), SUM(amount) FROM orders WHERE status = {s:String} "
                       "AND created_at >= {a:DateTime} AND created_at < {b:DateTime}",
                       parameters={"s": p["status"], "a": p["start"], "b": p["end"]}).result_rows

    B3 = {
        "q1_status": "SELECT status, COUNT(*), SUM(amount) FROM orders GROUP BY status",
        "q2_month": "SELECT toStartOfMonth(created_at) AS m, SUM(amount) FROM orders GROUP BY m ORDER BY m",
        "q3_distinct_users": "SELECT uniqExact(user_id) FROM orders",
        "q4_top_products": "SELECT product_id, SUM(amount) AS s FROM orders GROUP BY product_id ORDER BY s DESC LIMIT 10",
    }
    B4 = {
        "j1_country": "SELECT u.country, SUM(o.amount) FROM orders o JOIN users u ON u.id = o.user_id GROUP BY u.country",
        "j2_category": "SELECT p.category, SUM(o.amount) FROM orders o JOIN products p ON p.id = o.product_id GROUP BY p.category",
        "j3_top_users_in_category": """SELECT o.user_id, SUM(o.amount) AS s FROM orders o
            JOIN products p ON p.id = o.product_id JOIN users u ON u.id = o.user_id
            WHERE p.category = {c:String} GROUP BY o.user_id ORDER BY s DESC, o.user_id LIMIT 10""",
    }

    def b3(self, h, name):
        return h.query(self.B3[name]).result_rows

    def b4(self, h, name):
        params = {"c": self.q["b4_category"]} if name.startswith("j3") else None
        return h.query(self.B4[name], parameters=params).result_rows

    def fts(self, h, term):
        return h.query("SELECT id FROM products WHERE hasToken(lower(description), {t:String}) "
                       "OR hasToken(lower(name), {t:String}) ORDER BY id LIMIT 10",
                       parameters={"t": term.lower()}).result_rows

    def knn(self, h, vec, k):
        rows = h.query("SELECT id FROM products ORDER BY cosineDistance(embedding, {v:Array(Float32)}) "
                       f"LIMIT {int(k)}", parameters={"v": vec}).result_rows
        return [r[0] for r in rows]

    # ---------- writes ----------
    def insert(self, h, r):
        row = [r[c] for c in COLS]
        row[-1] = datetime.strptime(r["created_at"], "%Y-%m-%d %H:%M:%S")
        h.insert("orders", [row], column_names=COLS)

    def update(self, h, id_):
        h.command("ALTER TABLE orders UPDATE status = 'cancelled', amount = amount + 1 WHERE id = {id:Int64}",
                  parameters={"id": id_}, settings={"mutations_sync": 1})

    def delete(self, h, id_):
        h.command("DELETE FROM orders WHERE id = {id:Int64}", parameters={"id": id_})
