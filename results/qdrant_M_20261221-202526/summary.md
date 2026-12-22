# qdrant / M - qdrant_M_20261221-202526

- version: Qdrant 1.15.0
- dataset: {'users': 100000, 'products': 10000, 'orders': 1000000} products=amazon
- durability: default (WAL; wait=True waits until the change is applied)
- indexes: HNSW cosine (default m=16, ef_construct=100), full-text payload index on description
- time: 2026-12-21T13:25:29+00:00 -> 2026-12-21T13:31:36+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok ⚠️ | 14,059 rows/s (load 0.710s + index 0.330s) _(products only (vector + payload); users/orders not loaded)_ |
| A2 Single Insert | ok ⚠️ | 634.30 ops/s, p50 1.72 ms, p99 2.77 ms _(upsert one new point at a time (wait=True))_ |
| A3 Update / Delete | ok ⚠️ | update 827.20 ops/s (p50 1.14 ms), delete 918.70 ops/s (p50 1.04 ms) _(set_payload + delete point (wait=True))_ |
| B1 Point Lookup | ok ⚠️ | 1,753 ops/s, p50 0.561 ms, p99 0.772 ms _(retrieve a point by id from products (not orders))_ |
| B2 Range / Filter | unsupported |  |
| B3 Aggregation | unsupported |  |
| B4 JOIN | unsupported |  |
| C1 Full-text Search | ok ⚠️ | median 0.613 ms/query, avg hits 10.0/10 _(MatchText filter on a full-text payload index (no ranking))_ |
| C2 Vector Search | ok | p50 1.88 ms, p95 2.60 ms, recall@10 1.0 _(HNSW (cosine) - Qdrant's main strength)_ |
| D1 Concurrency | ok ⚠️ | best 3,482 ops/s @ 10 threads; @max threads 3,378 ops/s, p95 51.95 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok ⚠️ | 2,628 ops/s, p95 8.20 ms, errors 2 (300s) _(80% retrieve / 20% upsert on products)_ |
| E1 Storage Footprint | ok | 206.20 MB |
| E2 Memory Usage | ok | idle 28.40 MB, peak 451.80 MB (during D2) |
| E3 Cold Start | ok | 2.07 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |
