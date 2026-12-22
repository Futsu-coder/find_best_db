import io
import os
import time

import numpy as np
import psycopg
import pyarrow as pa
import pyarrow.csv as pacsv

from .. import config
from .base import Adapter

DSN = os.environ.get("PG_DSN", "host=postgres port=5432 dbname=bench user=postgres password=bench")

SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector;
DROP TABLE IF EXISTS orders, products, users CASCADE;
CREATE TABLE users(id bigint, name text, country text, created_at timestamp);
CREATE TABLE products(id bigint, name text, category text, price double precision, description text,
                      embedding vector({config.EMBED_DIM}));
CREATE TABLE orders(id bigint, user_id bigint, product_id bigint, quantity int, amount double precision,
                    status text, created_at timestamp);
"""

INDEXES = """
ALTER TABLE users ADD PRIMARY KEY (id);
ALTER TABLE products ADD PRIMARY KEY (id);
ALTER TABLE orders ADD PRIMARY KEY (id);
CREATE INDEX orders_status_created ON orders(status, created_at);
ALTER TABLE products ADD COLUMN tsv tsvector
    GENERATED ALWAYS AS (to_tsvector('english', coalesce(name, '') || ' ' || coalesce(description, ''))) STORED;
CREATE INDEX products_tsv ON products USING gin(tsv);
CREATE INDEX products_embedding ON products USING hnsw (embedding vector_cosine_ops);
ANALYZE;
"""


def vec_literal(v):
    return "[" + ",".join(f"{float(x):.6f}" for x in v) + "]"


class PostgresAdapter(Adapter):
    name = "postgres"
    supports = {"E3", "A1", "E1", "B1", "B2", "B3", "B4", "C1", "C2", "A2", "A3", "D1", "D2"}
    partial = {"C1", "C2"}
    notes = {"A1": "COPY (CSV) for users/orders, then indexes after loading", "C1": "tsvector + GIN (ts_rank)",
             "C2": "pgvector HNSW (cosine)"}
    durability = "default (fsync=on, synchronous_commit=on)"
    index_notes = "PK id, orders(status, created_at), GIN tsvector, HNSW pgvector"

    def ping(self):
        with psycopg.connect(DSN, connect_timeout=2) as c:
            c.execute("SELECT 1")

    def setup(self):
        self.conn = psycopg.connect(DSN, autocommit=True)

    def server_version(self):
        v = self.conn.execute("SELECT version()").fetchone()[0]
        try:
            # Called before the schema creates the extension, so fall back to the version the image ships
            pv = self.conn.execute(
                "SELECT coalesce((SELECT extversion FROM pg_extension WHERE extname = 'vector'), "
                "(SELECT default_version FROM pg_available_extensions WHERE name = 'vector'))").fetchone()
            v += f" | pgvector {pv[0] if pv and pv[0] else 'n/a'}"
        except Exception:  # noqa: BLE001
            pass
        return v

    def new_handle(self):
        return psycopg.connect(DSN, autocommit=True)

    def close(self):
        self.conn.close()

    # ---------- A1 ----------
    def _copy_csv(self, cur, table, cols):
        with cur.copy(f"COPY {table} ({','.join(cols)}) FROM STDIN (FORMAT csv)") as cp:
            for b in self.batches(table, columns=cols):
                buf = io.BytesIO()
                pacsv.write_csv(pa.Table.from_batches([b]), buf, pacsv.WriteOptions(include_header=False))
                cp.write(buf.getvalue())

    def create_schema(self):
        self.conn.execute(SCHEMA)

    def load(self):
        self.create_schema()
        t = time.perf_counter()
        with self.conn.cursor() as cur:
            self._copy_csv(cur, "users", ["id", "name", "country", "created_at"])
            self._copy_csv(cur, "orders", ["id", "user_id", "product_id", "quantity", "amount", "status", "created_at"])
            with cur.copy("COPY products (id, name, category, price, description, embedding) FROM STDIN") as cp:
                for b in self.batches("products", batch_size=5000):
                    d = b.to_pydict()
                    emb = np.asarray(b.column("embedding").flatten().to_numpy(zero_copy_only=False),
                                     dtype=np.float32).reshape(-1, config.EMBED_DIM)
                    for i in range(len(d["id"])):
                        cp.write_row((d["id"][i], d["name"][i], d["category"][i], d["price"][i],
                                      d["description"][i], vec_literal(emb[i])))
        load_s = time.perf_counter() - t
        t = time.perf_counter()
        self.conn.execute(INDEXES)
        index_s = time.perf_counter() - t
        return {"rows": self.total_rows(), "load_s": load_s, "index_s": index_s}

    def prepare_storage(self):
        self.conn.execute("CHECKPOINT")

    # ---------- reads ----------
    def point(self, h, id_):
        return h.execute("SELECT * FROM orders WHERE id = %s", (id_,)).fetchone()

    def b2(self, h, p):
        return h.execute("SELECT COUNT(*), SUM(amount) FROM orders WHERE status = %s AND created_at >= %s "
                         "AND created_at < %s", (p["status"], p["start"], p["end"])).fetchall()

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
            WHERE p.category = %s GROUP BY o.user_id ORDER BY s DESC, o.user_id LIMIT 10""",
    }

    def b3(self, h, name):
        return h.execute(self.B3[name]).fetchall()

    def b4(self, h, name):
        args = (self.q["b4_category"],) if name.startswith("j3") else ()
        return h.execute(self.B4[name], args).fetchall()

    def fts(self, h, term):
        return h.execute("""SELECT id FROM products, plainto_tsquery('english', %s) q
                            WHERE tsv @@ q ORDER BY ts_rank(tsv, q) DESC, id LIMIT 10""", (term,)).fetchall()

    def knn(self, h, vec, k):
        rows = h.execute("SELECT id FROM products ORDER BY embedding <=> %s::vector LIMIT %s",
                         (vec_literal(vec), k)).fetchall()
        return [r[0] for r in rows]

    # ---------- writes ----------
    def insert(self, h, r):
        h.execute("INSERT INTO orders VALUES (%s,%s,%s,%s,%s,%s,%s)",
                  (r["id"], r["user_id"], r["product_id"], r["quantity"], r["amount"], r["status"], r["created_at"]))

    def update(self, h, id_):
        h.execute("UPDATE orders SET status = 'cancelled', amount = amount + 1 WHERE id = %s", (id_,))

    def delete(self, h, id_):
        h.execute("DELETE FROM orders WHERE id = %s", (id_,))
