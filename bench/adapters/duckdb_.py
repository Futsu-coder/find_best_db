import os
import time

import duckdb

from .. import config
from .base import Adapter


class DuckDBAdapter(Adapter):
    name = "duckdb"
    embedded = True
    supports = {"E3", "A1", "E1", "B1", "B2", "B3", "B4", "C1", "C2", "A2", "A3", "D1", "D2"}
    partial = {"A2", "A3", "C1", "C2"}
    notes = {"A1": "loads straight from Parquet with read_parquet (DuckDB's best practice)",
             "C1": "fts extension (BM25, porter stemmer, stopwords=none)", "C2": "array_cosine_distance (exact brute-force search, no index)"}
    durability = "default (WAL + fsync on commit)"
    index_notes = "unique index on orders(id), FTS index on products(name, description) without a stopword list; no vector index"

    def __init__(self, size, workdir, queries):
        super().__init__(size, workdir, queries)
        os.makedirs(config.DBDATA_DIR, exist_ok=True)
        self.file = os.path.join(config.DBDATA_DIR, f"bench_{size}.duckdb")

    def _connect(self):
        c = duckdb.connect(self.file, config={"threads": 4, "memory_limit": os.environ.get("BENCH_DUCKDB_MEM", "4GB")})
        c.execute("INSTALL fts; LOAD fts;")
        return c

    def setup(self):
        for suffix in ("", ".wal"):
            if os.path.exists(self.file + suffix):
                os.remove(self.file + suffix)
        self.conn = self._connect()

    def server_version(self):
        return f"DuckDB {duckdb.__version__}"

    def new_handle(self):
        return self.conn.cursor()

    def close(self):
        self.conn.close()

    def load(self):
        c = self.conn
        t = time.perf_counter()
        for table in ("users", "products", "orders"):
            cols = f"* REPLACE (embedding::FLOAT[{config.EMBED_DIM}] AS embedding)" if table == "products" else "*"
            c.execute(f"CREATE TABLE {table} AS SELECT {cols} FROM read_parquet('{self.path(table)}')")
        load_s = time.perf_counter() - t
        t = time.perf_counter()
        c.execute("CREATE UNIQUE INDEX orders_id ON orders(id)")
        c.execute("PRAGMA create_fts_index('products', 'id', 'name', 'description', stopwords='none', overwrite=1)")
        c.execute("CHECKPOINT")
        index_s = time.perf_counter() - t
        return {"rows": self.total_rows(), "load_s": load_s, "index_s": index_s}

    def prepare_storage(self):
        self.conn.execute("CHECKPOINT")

    def storage_bytes(self):
        return sum(os.path.getsize(self.file + s) for s in ("", ".wal") if os.path.exists(self.file + s))

    def cold_open(self):
        self.conn.close()
        t = time.perf_counter()
        self.conn = self._connect()
        self.conn.execute("SELECT * FROM orders WHERE id = 1").fetchone()
        return time.perf_counter() - t

    # ---------- reads ----------
    def point(self, h, id_):
        return h.execute("SELECT * FROM orders WHERE id = ?", [id_]).fetchone()

    def b2(self, h, p):
        return h.execute("SELECT COUNT(*), SUM(amount) FROM orders WHERE status = ? AND created_at >= ?::TIMESTAMP "
                         "AND created_at < ?::TIMESTAMP", [p["status"], p["start"], p["end"]]).fetchall()

    B3 = {
        "q1_status": "SELECT status, COUNT(*), SUM(amount) FROM orders GROUP BY status",
        "q2_month": "SELECT date_trunc('month', created_at) AS m, SUM(amount) FROM orders GROUP BY m ORDER BY m",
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
        args = [self.q["b4_category"]] if name.startswith("j3") else []
        return h.execute(self.B4[name], args).fetchall()

    def fts(self, h, term):
        return h.execute("""SELECT id FROM (SELECT id, fts_main_products.match_bm25(id, ?) AS score FROM products) sq
                            WHERE score IS NOT NULL ORDER BY score DESC LIMIT 10""", [term]).fetchall()

    def knn(self, h, vec, k):
        rows = h.execute(f"SELECT id FROM products ORDER BY array_cosine_distance(embedding, ?::FLOAT[{config.EMBED_DIM}]) "
                         f"LIMIT {int(k)}", [vec]).fetchall()
        return [r[0] for r in rows]

    # ---------- writes ----------
    def insert(self, h, r):
        h.execute("INSERT INTO orders VALUES (?,?,?,?,?,?,?::TIMESTAMP)",
                  [r["id"], r["user_id"], r["product_id"], r["quantity"], r["amount"], r["status"], r["created_at"]])

    def update(self, h, id_):
        h.execute("UPDATE orders SET status = 'cancelled', amount = amount + 1 WHERE id = ?", [id_])

    def delete(self, h, id_):
        h.execute("DELETE FROM orders WHERE id = ?", [id_])
