# sqlite / M - sqlite_M_20261221-194959

- version: SQLite 3.46.1, sqlite-vec v0.1.9
- dataset: {'users': 100000, 'products': 10000, 'orders': 1000000} products=amazon
- durability: journal_mode=WAL, synchronous=FULL (fsync on every commit)
- indexes: PK id on every table, orders(status, created_at), FTS5 on products(name, description), vec0 for embedding
- time: 2026-12-21T12:50:00+00:00 -> 2026-12-21T12:56:27+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 491,798 rows/s (load 2.26s + index 1.19s) |
| A2 Single Insert | ok | 1,283 ops/s, p50 0.437 ms, p99 2.66 ms |
| A3 Update / Delete | ok | update 1,938 ops/s (p50 0.437 ms), delete 2,013 ops/s (p50 0.432 ms) |
| B1 Point Lookup | ok | 178,882 ops/s, p50 0.005 ms, p99 0.011 ms |
| B2 Range / Filter | ok | total 57.69 ms over 10 queries (median per query 1.83 ms) |
| B3 Aggregation | ok | total 1,901 ms over 4 queries (median per query 531.25 ms) |
| B4 JOIN | ok | total 1,549 ms over 3 queries (median per query 587.82 ms) |
| C1 Full-text Search | ok ⚠️ | median 0.076 ms/query, avg hits 10.0/10 _(FTS5 (bm25))_ |
| C2 Vector Search | ok ⚠️ | p50 3.19 ms, p95 3.90 ms, recall@10 1.0 _(sqlite-vec extension (exact brute-force search))_ |
| D1 Concurrency | ok | best 249,255 ops/s @ 1 threads; @max threads 3,032 ops/s, p95 21.18 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 9,607 ops/s, p95 0.471 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 136.50 MB |
| E2 Memory Usage | ok | idle 37.20 MB, peak 974.70 MB (during D2) |
| E3 Cold Start | ok | 0.001 s _(Embedded: close, reopen the loaded DB file, run the first query)_ |

Result check (hash should match across DBs):
- B2: b2_0=ab24c0d8, b2_1=5cac8ae8, b2_2=3b7e75b6, b2_3=e96c6153, b2_4=3bcee56c, b2_5=913ac9aa, b2_6=5f0d2fa0, b2_7=cc8cc3fc, b2_8=109ec294, b2_9=f11c4a6a
- B3: q1_status=11be3027, q2_month=bf447631, q3_distinct_users=35b9f2bc, q4_top_products=f8eb0d13
- B4: j1_country=a02a3b98, j2_category=bf170d34, j3_top_users_in_category=9e5be988
