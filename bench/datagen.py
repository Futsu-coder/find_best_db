"""Builds the dataset (users, products, orders) plus the test-query set.

users, orders  -> generated with Faker + NumPy (fixed seed)
products       -> synthetic (Faker) or real text from Amazon Reviews 2023 (a meta_*.jsonl file)
embedding      -> computed locally with fastembed (all-MiniLM-L6-v2, 384 dims)
"""
import json
import os
import re
import time
from collections import Counter
from datetime import datetime, timezone

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from . import config

COUNTRIES = ["TH", "US", "JP", "CN", "IN", "DE", "GB", "FR", "BR", "ID", "VN", "MY", "SG", "PH", "KR",
             "AU", "CA", "MX", "IT", "ES", "NL", "SE", "PL", "TR", "SA", "AE", "EG", "NG", "ZA", "AR"]
CATEGORIES = ["Electronics", "Books", "Home", "Kitchen", "Beauty", "Toys", "Sports", "Garden", "Automotive",
              "Fashion", "Health", "Music", "Office", "Pets", "Tools", "Baby", "Grocery", "Games", "Outdoors", "Art"]

STOPWORDS = set("""about above after again against because before being below between both could does doing
during each further having here hers herself himself itself just more most other ourselves over same should
some such than that their theirs them themselves then there these they this those through under until very
what when where which while whom with would your yours yourself yourselves into only also from have will been
were make made using used product products item items great quality perfect easy best""".split())

USER_START = int(datetime(2023, 1, 1, tzinfo=timezone.utc).timestamp())
ORDER_START = int(datetime(2024, 1, 1, tzinfo=timezone.utc).timestamp())
END_TS = int(datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp())


def log(msg):
    print(f"[generate] {msg}", flush=True)


# ---------------------------------------------------------------- users
def gen_users(n, rng, faker):
    log(f"users: {n:,}")
    # Faker is slow, so build a pool of names and draw from it at random
    pool = [faker.name() for _ in range(min(n, 50_000))]
    names = [pool[i] for i in rng.integers(0, len(pool), n)]
    country_w = np.linspace(3, 1, len(COUNTRIES)); country_w /= country_w.sum()
    countries = rng.choice(COUNTRIES, size=n, p=country_w)
    created = rng.integers(USER_START, END_TS, n)
    return pa.table({
        "id": pa.array(np.arange(1, n + 1, dtype=np.int64)),
        "name": pa.array(names, pa.string()),
        "country": pa.array(countries, pa.string()),
        "created_at": pa.array(created, pa.timestamp("s")),
    })


# ---------------------------------------------------------------- products
def products_synthetic(n, rng, faker):
    log(f"products (synthetic): {n:,}")
    rows = []
    for i in range(n):
        rows.append({
            "name": faker.catch_phrase(),
            "category": CATEGORIES[int(rng.integers(0, len(CATEGORIES)))],
            "price": round(float(rng.uniform(1, 500)), 2),
            "description": " ".join(faker.paragraphs(nb=2)),
        })
    return rows


def _join_text(v):
    if v is None:
        return ""
    if isinstance(v, list):
        return " ".join(str(x) for x in v if x)
    return str(v)


def products_amazon(n, path, rng):
    log(f"products (Amazon Reviews 2023): {n:,} from {path}")
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            title = (d.get("title") or "").strip()
            desc = (_join_text(d.get("description")) + " " + _join_text(d.get("features"))).strip()
            if not title or len(desc) < 50:
                continue
            try:
                price = float(str(d.get("price")).replace("$", "").replace(",", ""))
            except (TypeError, ValueError):
                price = round(float(rng.uniform(1, 500)), 2)
            cats = d.get("categories") or []
            category = (cats[1] if len(cats) > 1 else (cats[0] if cats else d.get("main_category"))) or "Other"
            rows.append({"name": title[:300], "category": str(category)[:100], "price": price,
                         "description": desc[:4000]})
            if len(rows) >= n:
                break
    if len(rows) < n:
        raise SystemExit(f"The Amazon file only has {len(rows):,} usable products but {n:,} are needed. "
                         "Use a bigger category or a smaller size.")
    return rows


def embed_texts(texts, fake=False):
    if fake:
        log("embedding: FAKE mode (random vectors, for testing the code only)")
        rng = np.random.default_rng(config.SEED + 7)
        v = rng.normal(size=(len(texts), config.EMBED_DIM)).astype(np.float32)
    else:
        from fastembed import TextEmbedding
        log(f"embedding: {len(texts):,} texts with {config.EMBED_MODEL} (the model downloads on the first run)")
        model = TextEmbedding(model_name=config.EMBED_MODEL)
        t = time.time()
        v = np.array(list(model.embed(texts, batch_size=128)), dtype=np.float32)
        log(f"embedding done in {time.time() - t:.0f}s")
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    return v


def build_products(rows, emb):
    n = len(rows)
    return pa.table({
        "id": pa.array(np.arange(1, n + 1, dtype=np.int64)),
        "name": pa.array([r["name"] for r in rows], pa.string()),
        "category": pa.array([r["category"] for r in rows], pa.string()),
        "price": pa.array([r["price"] for r in rows], pa.float64()),
        "description": pa.array([r["description"] for r in rows], pa.string()),
        "embedding": pa.FixedSizeListArray.from_arrays(pa.array(emb.reshape(-1)), config.EMBED_DIM),
    })


# ---------------------------------------------------------------- orders
def write_orders(path, n, n_users, prices, rng, chunk=1_000_000):
    log(f"orders: {n:,}")
    schema = pa.schema([("id", pa.int64()), ("user_id", pa.int64()), ("product_id", pa.int64()),
                        ("quantity", pa.int32()), ("amount", pa.float64()), ("status", pa.string()),
                        ("created_at", pa.timestamp("s"))])
    n_products = len(prices)
    with pq.ParquetWriter(path, schema) as w:
        for start in range(0, n, chunk):
            m = min(chunk, n - start)
            ids = np.arange(start + 1, start + m + 1, dtype=np.int64)
            # Skewed so some users/products are popular (closer to real data)
            uid = (np.minimum(rng.pareto(1.2, m), 50) / 50 * (n_users - 1)).astype(np.int64) + 1
            uid = np.where(rng.random(m) < 0.5, rng.integers(1, n_users + 1, m), uid)
            pid = (np.minimum(rng.pareto(1.0, m), 50) / 50 * (n_products - 1)).astype(np.int64) + 1
            pid = np.where(rng.random(m) < 0.5, rng.integers(1, n_products + 1, m), pid)
            qty = rng.integers(1, 6, m).astype(np.int32)
            amount = np.round(prices[pid - 1] * qty, 2)
            status = rng.choice(config.STATUSES, size=m, p=config.STATUS_WEIGHTS)
            created = rng.integers(ORDER_START, END_TS, m)
            w.write_table(pa.table({
                "id": ids, "user_id": uid, "product_id": pid, "quantity": qty, "amount": amount,
                "status": pa.array(status, pa.string()), "created_at": pa.array(created, pa.timestamp("s")),
            }, schema=schema))


# ---------------------------------------------------------------- queries
def pick_fts_terms(descriptions, k, rng):
    df = Counter()
    for d in descriptions:
        df.update(set(re.findall(r"[a-z]{5,}", d.lower())))
    n = len(descriptions)
    lo, hi = max(2, int(n * 0.005)), max(3, int(n * 0.05))
    cands = sorted(w for w, c in df.items() if lo <= c <= hi and w not in STOPWORDS)
    if len(cands) < k:
        cands = [w for w, _ in df.most_common(200) if w not in STOPWORDS]
    return [str(x) for x in rng.choice(cands, size=min(k, len(cands)), replace=False)]


def build_queries(size, emb, products_tbl, rng):
    s = config.SIZES[size]
    p = config.PARAMS
    n_o, n_p = s["orders"], s["products"]
    cut_o, cut_p = int(n_o * 0.8), int(n_p * 0.8)

    # Read ids come from the first 80%; update/delete ids come from the last 20%, so they never overlap
    tail_o = rng.permutation(np.arange(cut_o + 1, n_o + 1))
    tail_p = rng.permutation(np.arange(cut_p + 1, n_p + 1))
    q = {
        "size": size,
        "counts": s,
        "order_point_ids": rng.integers(1, cut_o + 1, p["point_ops"]).tolist(),
        "order_update_ids": tail_o[: p["update_ops"]].tolist(),
        "order_delete_ids": tail_o[p["update_ops"]: p["update_ops"] + p["delete_ops"]].tolist(),
        "product_point_ids": rng.integers(1, cut_p + 1, p["point_ops"]).tolist(),
        "product_update_ids": tail_p[: min(p["update_ops"], len(tail_p) // 2)].tolist(),
        "product_delete_ids": tail_p[len(tail_p) // 2:][: p["delete_ops"]].tolist(),
    }

    b2 = []
    for _ in range(p["b2_queries"]):
        start = int(rng.integers(ORDER_START, END_TS - 31 * 86400))
        b2.append({"status": str(rng.choice(config.STATUSES[:3])),
                   "start": datetime.fromtimestamp(start, timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                   "end": datetime.fromtimestamp(start + 30 * 86400, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")})
    q["b2"] = b2

    cats = products_tbl.column("category").to_pylist()
    q["b4_category"] = Counter(cats).most_common(1)[0][0]
    q["fts_terms"] = pick_fts_terms(products_tbl.column("description").to_pylist(), p["fts_terms"], rng)

    # Vector queries: real product vectors with a little noise; the ground truth comes from brute force
    idx = rng.choice(n_p, size=p["vector_queries"], replace=False)
    qv = emb[idx] + rng.normal(scale=0.05, size=(len(idx), emb.shape[1])).astype(np.float32)
    qv /= np.linalg.norm(qv, axis=1, keepdims=True)
    sims = qv @ emb.T
    top = np.argsort(-sims, axis=1)[:, : p["knn_k"]] + 1  # product ids start at 1
    q["vectors"] = [{"vector": [round(float(x), 6) for x in v], "truth": t.tolist()} for v, t in zip(qv, top)]
    return q


# ---------------------------------------------------------------- main
def generate(size, products_source="synthetic", amazon_file=None, fake_embeddings=False, out_dir=None):
    from faker import Faker
    s = config.SIZES[size]
    out = out_dir or os.path.join(config.DATA_DIR, size)
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(config.SEED)
    faker = Faker("en_US")
    Faker.seed(config.SEED)
    t0 = time.time()

    pq.write_table(gen_users(s["users"], rng, faker), os.path.join(out, "users.parquet"))

    if products_source == "amazon":
        if not amazon_file or not os.path.exists(amazon_file):
            raise SystemExit(f"Amazon file not found: {amazon_file}")
        rows = products_amazon(s["products"], amazon_file, rng)
    else:
        rows = products_synthetic(s["products"], rng, faker)
    emb = embed_texts([(r["name"] + ". " + r["description"])[:1000] for r in rows], fake=fake_embeddings)
    products = build_products(rows, emb)
    pq.write_table(products, os.path.join(out, "products.parquet"))

    prices = np.array([r["price"] for r in rows], dtype=np.float64)
    write_orders(os.path.join(out, "orders.parquet"), s["orders"], s["users"], prices, rng)

    log("building test queries + ground truth")
    q = build_queries(size, emb, products, np.random.default_rng(config.SEED + 1))
    with open(os.path.join(out, "queries.json"), "w", encoding="utf-8") as f:
        json.dump(q, f)

    meta = {"size": size, "counts": s, "products_source": products_source,
            "amazon_file": os.path.basename(amazon_file) if amazon_file else None,
            "fake_embeddings": fake_embeddings, "seed": config.SEED, "embed_model": config.EMBED_MODEL,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "seconds": round(time.time() - t0, 1)}
    with open(os.path.join(out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    log(f"done in {meta['seconds']}s -> {out}")
