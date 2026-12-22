# opensearch / L - opensearch_L_20261221-235329

- version: OpenSearch 3.1.0
- dataset: {'users': 1000000, 'products': 100000, 'orders': 10000000} products=amazon
- durability: default (translog durability=request, fsync on every request)
- limits: 4 CPU / 8 GB per container (size L profile)
- indexes: single shard, 0 replicas; keyword status, date created_at, text description, knn_vector HNSW
- time: 2026-12-21T16:53:30+00:00 -> 2026-12-21T17:02:52+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 63,184 rows/s (load 175.68s + index 0.170s) _(parallel_bulk 4 threads, refresh_interval=-1 while loading)_ |
| A2 Single Insert | ok ⚠️ | 314.90 ops/s, p50 2.77 ms, p99 9.88 ms _(index one document at a time (refresh=false))_ |
| A3 Update / Delete | ok ⚠️ | update 328.20 ops/s (p50 2.81 ms), delete 371.90 ops/s (p50 2.48 ms) |
| B1 Point Lookup | ok | 1,677 ops/s, p50 0.563 ms, p99 1.06 ms |
| B2 Range / Filter | ok | total 25.49 ms over 10 queries (median per query 2.57 ms) |
| B3 Aggregation | ok ⚠️ | total 16.25 ms over 4 queries (median per query 2.65 ms) _(aggregations; q3 uses cardinality (approximate, not exact))_ |
| B4 JOIN | unsupported | OpenSearch has no JOIN |
| C1 Full-text Search | ok | median 2.48 ms/query, avg hits 10.0/10 _(match query (BM25))_ |
| C2 Vector Search | ok | p50 2.93 ms, p95 3.61 ms, recall@10 0.876 _(k-NN HNSW (Lucene engine, cosine))_ |
| D1 Concurrency | ok | best 2,908 ops/s @ 10 threads; @max threads 2,828 ops/s, p95 35.39 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 2,638 ops/s, p95 8.27 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 1,230 MB |
| E2 Memory Usage | ok | idle 4,656 MB, peak 4,908 MB (during D2) |
| E3 Cold Start | ok | 14.73 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |

Result check (hash should match across DBs):
- B2: b2_0=9514cc34, b2_1=e2f8ddad, b2_2=38fa5875, b2_3=8e085705, b2_4=d5471350, b2_5=7fc47965, b2_6=2d78c96c, b2_7=10440927, b2_8=90787882, b2_9=c8137fca
- B3: q1_status=a09d776b, q2_month=4fda69f5, q3_distinct_users=cea74842, q4_top_products=f07383fe
