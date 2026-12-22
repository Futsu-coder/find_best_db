import os
import sqlite3
import time

import numpy as np
import pyarrow.compute as pc

from .. import config
from .base import Adapter

TS_FMT = "%Y-%m-%d %H:%M:%S"


class SQLiteAdapter(Adapter):
    name = "sqlite"
    embedded = True
    supports = {"E3", "A1", "E1", "B1", "B2", "B3", "B4", "C1", "C2", "A2", "A3", "D1", "D2"}
    partial = {"C1", "C2"}
    notes = {"C1": "FTS5 (bm25)", "C2": "sqlite-vec extension (exact brute-force search)",
             "D1": "WAL mode: concurrent reads, one writer at a time"}
    durability = "journal_mode=WAL, synchronous=FULL (fsync on every commit)"
    index_notes = "PK id on every table, orders(status, created_at), FTS5 on products(name, description), vec0 for embedding"

    def __init__(self, size, workdir, queries):
        super().__init__(size, workdir, queries)
        os.makedirs(config.DBDATA_DIR, exist_ok=True)
        self.file = os.path.join(config.DBDATA_DIR, f"bench_{size}.sqlite")

    def _connect(self):
        c = sqlite3.connect(self.file, timeout=30, check_same_thread=False, isolation_level=None)
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=FULL")
        c.execute("PRAGMA busy_timeout=30000")
        c.execute("PRAGMA cache_size=-262144")  # 256 MB
        c.enable_load_extension(True)
        import sqlite_vec
        sqlite_vec.load(c)
        c.enable_load_extension(False)
        return c

    def setup(self):
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(self.file + suffix):
                os.remove(self.file + suffix)
        self.conn = self._connect()

    def server_version(self):
        v = self.conn.execute("select sqlite_version(), vec_version()").fetchone()
        return f"SQLite {v[0]}, sqlite-vec {v[1]}"

    def new_handle(self):
        return self._connect()

    def close(self):
        self.conn.close()

    # ---------- A1 ----------
    def load(self):
        c = self.conn
        c.executescript("""
        CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT, country TEXT, created_at TEXT);
        CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT, category TEXT, price REAL, description TEXT);
        CREATE TABLE orders(id INTEGER PRIMARY KEY, user_id INTEGER, product_id INTEGER, quantity INTEGER,
                            amount REAL, status TEXT, created_at TEXT);
        """)
        c.execute(f"CREATE VIRTUAL TABLE vec_products USING vec0(embedding float[{config.EMBED_DIM}])")
        t = time.perf_counter()
        for table, cols in [("users", ["id", "name", "country", "created_at"]),
                            ("orders", ["id", "user_id", "product_id", "quantity", "amount", "status", "created_at"])]:
            c.execute("BEGIN")
            sql = f"INSERT INTO {table} VALUES ({','.join('?' * len(cols))})"
            for b in self.batches(table, columns=cols):
                arrs = [b.column(i) for i in range(len(cols))]
                arrs[-1] = pc.strftime(arrs[-1], format=TS_FMT)
                c.executemany(sql, zip(*[x.to_pylist() for x in arrs]))
            c.execute("COMMIT")
        c.execute("BEGIN")
        for b in self.batches("products", batch_size=10_000):
            d = b.to_pydict()
            c.executemany("INSERT INTO products VALUES (?,?,?,?,?)",
                          zip(d["id"], d["name"], d["category"], d["price"], d["description"]))
            emb = np.asarray(b.column("embedding").flatten().to_numpy(zero_copy_only=False),
                             dtype=np.float32).reshape(-1, config.EMBED_DIM)
            c.executemany("INSERT INTO vec_products(rowid, embedding) VALUES (?, ?)",
                          ((int(i), e.tobytes()) for i, e in zip(d["id"], emb)))
        c.execute("COMMIT")
        load_s = time.perf_counter() - t

        t = time.perf_counter()
        c.execute("CREATE INDEX orders_status_created ON orders(status, created_at)")
        c.execute("CREATE VIRTUAL TABLE products_fts USING fts5(name, description, content='products', content_rowid='id')")
        c.execute("INSERT INTO products_fts(products_fts) VALUES ('rebuild')")
        c.execute("ANALYZE")
        index_s = time.perf_counter() - t
        return {"rows": self.total_rows(), "load_s": load_s, "index_s": index_s}

    # ---------- E1 / E3 ----------
    def prepare_storage(self):
        self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def storage_bytes(self):
        return sum(os.path.getsize(self.file + s) for s in ("", "-wal", "-shm") if os.path.exists(self.file + s))

    def cold_open(self):
        self.conn.close()
        t = time.perf_counter()
        self.conn = self._connect()
        self.conn.execute("SELECT * FROM orders WHERE id = 1").fetchone()
        return time.perf_counter() - t

    # ---------- reads ----------
    def point(self, h, id_):
        return h.execute("SELECT * FROM orders WHERE id = ?", (id_,)).fetchone()

    def b2(self, h, p):
        return h.execute("SELECT COUNT(*), SUM(amount) FROM orders WHERE status = ? AND created_at >= ? AND created_at < ?",
                         (p["status"], p["start"], p["end"])).fetchall()

    B3 = {
        "q1_status": "SELECT status, COUNT(*), SUM(amount) FROM orders GROUP BY status",
        "q2_month": "SELECT substr(created_at, 1, 7) AS m, SUM(amount) FROM orders GROUP BY m ORDER BY m",
        "q3_distinct_users": "SELECT COUNT(DISTINCT user_id) FROM orders",
        "q4_top_products": "SELECT product_id, SUM(amount) AS s FROM orders GROUP BY product_id ORDER BY s DESC LIMIT 10",
    }
    B4 = {
        "j1_country": "SELECT u.country, SUM(o.amount) FROM orders o JOIN users u ON u.id = o.user_id GROUP BY u.country",
        "j2_category": "SELECT p.category, SUM(o.amount) FROM orders o JOIN products p ON p.id = o.product_id GROUP BY p.category",
        "j3_top_users_in_category": """SELECT o.user_id, SUM(o.amount) AS s FROM orders o
            JOIN products p ON p.id = o.product_id JOIN users u ON u.id = o.user_id
            WHERE p.category = ? GROUP BY o.user_id ORDER BY s DESC, o.user_id LIMIT 10""",
    }

    def b3(self, h, name):
        return h.execute(self.B3[name]).fetchall()

    def b4(self, h, name):
        args = (self.q["b4_category"],) if name.startswith("j3") else ()
        return h.execute(self.B4[name], args).fetchall()

    def fts(self, h, term):
        return h.execute("SELECT rowid FROM products_fts WHERE products_fts MATCH ? ORDER BY bm25(products_fts) LIMIT 10",
                         (term,)).fetchall()

    def knn(self, h, vec, k):
        rows = h.execute("SELECT rowid FROM vec_products WHERE embedding MATCH ? AND k = ?",
                         (np.asarray(vec, dtype=np.float32).tobytes(), k)).fetchall()
        return [r[0] for r in rows]

    # ---------- writes ----------
    def insert(self, h, r):
        h.execute("INSERT INTO orders VALUES (?,?,?,?,?,?,?)",
                  (r["id"], r["user_id"], r["product_id"], r["quantity"], r["amount"], r["status"], r["created_at"]))

    def update(self, h, id_):
        h.execute("UPDATE orders SET status = 'cancelled', amount = amount + 1 WHERE id = ?", (id_,))

    def delete(self, h, id_):
        h.execute("DELETE FROM orders WHERE id = ?", (id_,))
