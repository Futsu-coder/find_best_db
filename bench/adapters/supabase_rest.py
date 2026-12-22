"""Supabase through the REST API (PostgREST) - the way a real app calls Supabase.

Tables and indexes are created over a direct SQL connection (like running migrations in Supabase),
but every timed operation goes over HTTP. Aggregations, JOINs and searches go through RPC functions,
the usual Supabase pattern.
"""
import json
import os
import threading
import time

import numpy as np
import requests

from .. import config
from .postgres_ import INDEXES, PostgresAdapter, vec_literal

REST = os.environ.get("PGRST_URL", "http://postgrest:3000")

RPC_SQL = f"""
CREATE OR REPLACE FUNCTION b2(p_status text, p_start timestamp, p_end timestamp)
RETURNS TABLE(cnt bigint, total double precision) LANGUAGE sql STABLE AS $$
  SELECT COUNT(*), SUM(amount) FROM orders WHERE status = p_status AND created_at >= p_start AND created_at < p_end $$;
CREATE OR REPLACE FUNCTION b3_q1_status() RETURNS TABLE(status text, cnt bigint, total double precision)
LANGUAGE sql STABLE AS $$ SELECT status, COUNT(*), SUM(amount) FROM orders GROUP BY status $$;
CREATE OR REPLACE FUNCTION b3_q2_month() RETURNS TABLE(m timestamp, total double precision)
LANGUAGE sql STABLE AS $$ SELECT date_trunc('month', created_at) AS m, SUM(amount) FROM orders GROUP BY 1 ORDER BY 1 $$;
CREATE OR REPLACE FUNCTION b3_q3_distinct_users() RETURNS TABLE(cnt bigint)
LANGUAGE sql STABLE AS $$ SELECT COUNT(DISTINCT user_id) FROM orders $$;
CREATE OR REPLACE FUNCTION b3_q4_top_products() RETURNS TABLE(product_id bigint, total double precision)
LANGUAGE sql STABLE AS $$ SELECT product_id, SUM(amount) AS s FROM orders GROUP BY product_id ORDER BY s DESC LIMIT 10 $$;
CREATE OR REPLACE FUNCTION b4_j1_country() RETURNS TABLE(country text, total double precision)
LANGUAGE sql STABLE AS $$ SELECT u.country, SUM(o.amount) FROM orders o JOIN users u ON u.id = o.user_id GROUP BY u.country $$;
CREATE OR REPLACE FUNCTION b4_j2_category() RETURNS TABLE(category text, total double precision)
LANGUAGE sql STABLE AS $$ SELECT p.category, SUM(o.amount) FROM orders o JOIN products p ON p.id = o.product_id GROUP BY p.category $$;
CREATE OR REPLACE FUNCTION b4_j3_top_users_in_category(p_category text) RETURNS TABLE(user_id bigint, total double precision)
LANGUAGE sql STABLE AS $$ SELECT o.user_id, SUM(o.amount) AS s FROM orders o
  JOIN products p ON p.id = o.product_id JOIN users u ON u.id = o.user_id
  WHERE p.category = p_category GROUP BY o.user_id ORDER BY s DESC, o.user_id LIMIT 10 $$;
CREATE OR REPLACE FUNCTION c1_search(p_term text) RETURNS TABLE(id bigint)
LANGUAGE sql STABLE AS $$ SELECT id FROM products, plainto_tsquery('english', p_term) q
  WHERE tsv @@ q ORDER BY ts_rank(tsv, q) DESC, id LIMIT 10 $$;
DROP FUNCTION IF EXISTS c2_knn(text, int);
-- p_vec is typed as vector so PostgREST converts the JSON value once; a text parameter cast inside
-- ORDER BY can be re-parsed for every row (that made C2 ~20x slower than direct Postgres)
CREATE OR REPLACE FUNCTION c2_knn(p_vec vector({config.EMBED_DIM}), p_k int) RETURNS TABLE(id bigint)
LANGUAGE sql STABLE AS $$ SELECT id FROM products ORDER BY embedding <=> p_vec LIMIT p_k $$;
"""

_local = threading.local()


def _check(resp):
    """Like raise_for_status(), but keeps PostgREST's error body (code/message/hint) in the message."""
    if resp.status_code >= 400:
        raise requests.HTTPError(f"{resp.status_code} {resp.request.method} {resp.url} -> {resp.text[:300]}",
                                 response=resp)
    return resp


# Every RPC function returns its double precision column as "total". JSON writes a whole number such as
# 26174764.0 as 26174764, which Python reads as int, so the result hash would differ from direct Postgres.
FLOAT_COLS = {"total"}


def _rows(resp):
    return [tuple(float(v) if k in FLOAT_COLS and isinstance(v, int) else v for k, v in d.items())
            for d in _check(resp).json()]


TABLE_PROBES = ["/users?limit=1", "/products?limit=1", "/orders?limit=1"]
# Functions without arguments can be probed with GET; they are all loaded in the same schema reload as the rest
RPC_PROBES = ["/rpc/b3_q1_status", "/rpc/b3_q3_distinct_users", "/rpc/b4_j1_country", "/rpc/b4_j2_category"]


class SupabaseRestAdapter(PostgresAdapter):
    name = "supabase_rest"
    notes = {"A1": "POST JSON in batches of 5,000 rows through the REST API, then indexes over SQL",
             "B2": "RPC function", "B3": "RPC function", "B4": "RPC function",
             "C1": "RPC + tsvector/GIN", "C2": "RPC + pgvector HNSW"}
    durability = "same as postgres (fsync=on, synchronous_commit=on)"

    def ping(self):
        super().ping()
        requests.get(REST + "/", timeout=2).raise_for_status()

    def setup(self):
        super().setup()
        self.http = requests.Session()

    def server_version(self):
        v = super().server_version()
        try:
            srv = requests.get(REST + "/", timeout=5).headers.get("Server", "")
            v += f" | {srv}"
        except Exception:  # noqa: BLE001
            pass
        return v

    def new_handle(self):
        s = requests.Session()
        s.headers.update({"Content-Type": "application/json", "Prefer": "return=minimal"})
        return s

    def _reload_schema(self, probes):
        """Ask PostgREST to reload its schema cache and wait until EVERY probe answers.
        The NOTIFY is sent again every few seconds in case one was missed during a reload."""
        deadline = time.time() + 90
        last_notify = 0.0
        pending = list(probes)
        last = ""
        while time.time() < deadline:
            if time.time() - last_notify > 5:
                self.conn.execute("NOTIFY pgrst, 'reload schema'")
                last_notify = time.time()
            for probe in list(pending):
                r = requests.get(REST + probe, timeout=5)
                if r.status_code < 400:
                    pending.remove(probe)
                else:
                    last = f"{probe} -> {r.status_code} {r.text[:200]}"
            if not pending:
                time.sleep(0.5)  # let PostgREST settle after the reload
                if all(requests.get(REST + p, timeout=5).status_code < 400 for p in probes):
                    return
                pending = list(probes)
            time.sleep(0.25)
        raise RuntimeError(f"PostgREST did not see the new schema after 90s: {last}")

    def _post_batch(self, s, url, body, stats):
        """POST one batch. A 404 right after a schema reload is retried for up to 15s (counted in details)."""
        deadline = time.time() + 15
        while True:
            r = s.post(url, data=body)
            if r.status_code == 404 and time.time() < deadline:
                stats["retries_404"] += 1
                time.sleep(0.25)
                continue
            return _check(r)

    # ---------- A1 ----------
    def load(self):
        self.create_schema()
        self._reload_schema(TABLE_PROBES)
        s = self.new_handle()
        stats = {"retries_404": 0}
        t = time.perf_counter()
        for table, cols in [("users", ["id", "name", "country", "created_at"]),
                            ("orders", ["id", "user_id", "product_id", "quantity", "amount", "status", "created_at"])]:
            for b in self.batches(table, batch_size=5000, columns=cols):
                d = b.to_pydict()
                d["created_at"] = [x.strftime("%Y-%m-%d %H:%M:%S") for x in d["created_at"]]
                body = [dict(zip(cols, r)) for r in zip(*[d[c] for c in cols])]
                self._post_batch(s, f"{REST}/{table}", json.dumps(body), stats)
        for b in self.batches("products", batch_size=2000):
            d = b.to_pydict()
            emb = np.asarray(b.column("embedding").flatten().to_numpy(zero_copy_only=False),
                             dtype=np.float32).reshape(-1, config.EMBED_DIM)
            body = [{"id": d["id"][i], "name": d["name"][i], "category": d["category"][i], "price": d["price"][i],
                     "description": d["description"][i], "embedding": vec_literal(emb[i])} for i in range(len(d["id"]))]
            self._post_batch(s, f"{REST}/products", json.dumps(body), stats)
        load_s = time.perf_counter() - t
        t = time.perf_counter()
        self.conn.execute(INDEXES)
        index_s = time.perf_counter() - t
        self.conn.execute(RPC_SQL)
        self._reload_schema(TABLE_PROBES + RPC_PROBES)
        return {"rows": self.total_rows(), "load_s": load_s, "index_s": index_s, "details": stats}

    # ---------- reads ----------
    def point(self, h, id_):
        return _check(h.get(f"{REST}/orders", params={"id": f"eq.{id_}"})).json()

    def _rpc(self, h, fn, args=None):
        return _rows(h.post(f"{REST}/rpc/{fn}", data=json.dumps(args or {}),
                            headers={"Prefer": "return=representation"}))

    def b2(self, h, p):
        return self._rpc(h, "b2", {"p_status": p["status"], "p_start": p["start"], "p_end": p["end"]})

    def b3(self, h, name):
        return self._rpc(h, f"b3_{name}")

    def b4(self, h, name):
        args = {"p_category": self.q["b4_category"]} if name.startswith("j3") else {}
        return self._rpc(h, f"b4_{name}", args)

    def fts(self, h, term):
        return self._rpc(h, "c1_search", {"p_term": term})

    def knn(self, h, vec, k):
        return [r[0] for r in self._rpc(h, "c2_knn", {"p_vec": vec_literal(vec), "p_k": k})]

    # ---------- writes ----------
    def insert(self, h, r):
        _check(h.post(f"{REST}/orders", data=json.dumps(r)))

    def update(self, h, id_):
        _check(h.patch(f"{REST}/orders", params={"id": f"eq.{id_}"}, data=json.dumps({"status": "cancelled"})))

    def delete(self, h, id_):
        _check(h.delete(f"{REST}/orders", params={"id": f"eq.{id_}"}))
