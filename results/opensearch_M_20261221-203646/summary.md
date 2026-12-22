# opensearch / M - opensearch_M_20261221-203646

- version: OpenSearch 3.1.0
- dataset: {'users': 100000, 'products': 10000, 'orders': 1000000} products=amazon
- durability: default (translog durability=request, fsync on every request)
- indexes: single shard, 0 replicas; keyword status, date created_at, text description, knn_vector HNSW
- time: 2026-12-21T13:36:48+00:00 -> 2026-12-21T13:43:29+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 60,187 rows/s (load 18.44s + index 1.74s) _(parallel_bulk 4 threads, refresh_interval=-1 while loading)_ |
| A2 Single Insert | ok ⚠️ | 356.30 ops/s, p50 2.63 ms, p99 6.11 ms _(index one document at a time (refresh=false))_ |
| A3 Update / Delete | ok ⚠️ | update 346.80 ops/s (p50 2.73 ms), delete 367.60 ops/s (p50 2.47 ms) |
| B1 Point Lookup | ok | 1,506 ops/s, p50 0.599 ms, p99 1.48 ms |
| B2 Range / Filter | ok | total 25.07 ms over 10 queries (median per query 2.47 ms) |
| B3 Aggregation | ok ⚠️ | total 17.33 ms over 4 queries (median per query 3.03 ms) _(aggregations; q3 uses cardinality (approximate, not exact))_ |
| B4 JOIN | unsupported | OpenSearch has no JOIN |
| C1 Full-text Search | ok | median 2.51 ms/query, avg hits 10.0/10 _(match query (BM25))_ |
| C2 Vector Search | ok | p50 2.34 ms, p95 3.06 ms, recall@10 0.938 _(k-NN HNSW (Lucene engine, cosine))_ |
| D1 Concurrency | ok | best 2,904 ops/s @ 50 threads; @max threads 2,904 ops/s, p95 34.72 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 2,677 ops/s, p95 8.15 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 119.40 MB |
| E2 Memory Usage | ok | idle 3,615 MB, peak 3,810 MB (during D2) |
| E3 Cold Start | ok | 13.45 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |

Result check (hash should match across DBs):
- B2: b2_0=ab24c0d8, b2_1=5cac8ae8, b2_2=3b7e75b6, b2_3=e96c6153, b2_4=3bcee56c, b2_5=913ac9aa, b2_6=5f0d2fa0, b2_7=cc8cc3fc, b2_8=109ec294, b2_9=f11c4a6a
- B3: q1_status=11be3027, q2_month=bf447631, q3_distinct_users=35b9f2bc, q4_top_products=f8eb0d13
