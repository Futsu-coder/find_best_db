# qdrant / L - qdrant_L_20261221-234438

- version: Qdrant 1.15.0
- dataset: {'users': 1000000, 'products': 100000, 'orders': 10000000} products=amazon
- durability: default (WAL; wait=True waits until the change is applied)
- limits: 4 CPU / 8 GB per container (size L profile)
- indexes: HNSW cosine (default m=16, ef_construct=100), full-text payload index on description
- time: 2026-12-21T16:44:40+00:00 -> 2026-12-21T16:53:08+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok ⚠️ | 11,925 rows/s (load 8.39s + index 133.25s) _(products only (vector + payload); users/orders not loaded)_ |
| A2 Single Insert | ok ⚠️ | 548.30 ops/s, p50 1.80 ms, p99 4.52 ms _(upsert one new point at a time (wait=True))_ |
| A3 Update / Delete | ok ⚠️ | update 814.30 ops/s (p50 1.06 ms), delete 767.50 ops/s (p50 1.03 ms) _(set_payload + delete point (wait=True))_ |
| B1 Point Lookup | ok ⚠️ | 1,751 ops/s, p50 0.560 ms, p99 0.789 ms _(retrieve a point by id from products (not orders))_ |
| B2 Range / Filter | unsupported |  |
| B3 Aggregation | unsupported |  |
| B4 JOIN | unsupported |  |
| C1 Full-text Search | ok ⚠️ | median 0.636 ms/query, avg hits 10.0/10 _(MatchText filter on a full-text payload index (no ranking))_ |
| C2 Vector Search | ok | p50 1.80 ms, p95 2.43 ms, recall@10 0.996 _(HNSW (cosine) - Qdrant's main strength)_ |
| D1 Concurrency | ok ⚠️ | best 3,477 ops/s @ 10 threads; @max threads 3,356 ops/s, p95 52.56 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok ⚠️ | 2,178 ops/s, p95 10.23 ms, errors 0 (300s) _(80% retrieve / 20% upsert on products)_ |
| E1 Storage Footprint | ok | 444.20 MB |
| E2 Memory Usage | ok | idle 26.90 MB, peak 503.30 MB (during A1) |
| E3 Cold Start | ok | 2.08 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |
