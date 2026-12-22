# sqlite / L - sqlite_L_20261221-222337

- version: SQLite 3.46.1, sqlite-vec v0.1.9
- dataset: {'users': 1000000, 'products': 100000, 'orders': 10000000} products=amazon
- durability: journal_mode=WAL, synchronous=FULL (fsync on every commit)
- limits: 4 CPU / 8 GB per container (size L profile)
- indexes: PK id on every table, orders(status, created_at), FTS5 on products(name, description), vec0 for embedding
- time: 2026-12-21T15:23:40+00:00 -> 2026-12-21T15:37:34+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 494,939 rows/s (load 22.43s + index 17.09s) |
| A2 Single Insert | ok | 1,368 ops/s, p50 0.537 ms, p99 1.75 ms |
| A3 Update / Delete | ok | update 1,775 ops/s (p50 0.471 ms), delete 2,067 ops/s (p50 0.436 ms) |
| B1 Point Lookup | ok | 163,416 ops/s, p50 0.005 ms, p99 0.019 ms |
| B2 Range / Filter | ok | total 1,439 ms over 10 queries (median per query 36.68 ms) |
| B3 Aggregation | ok | total 37,828 ms over 4 queries (median per query 8,054 ms) |
| B4 JOIN | ok | total 30,588 ms over 3 queries (median per query 11,201 ms) |
| C1 Full-text Search | ok ⚠️ | median 0.538 ms/query, avg hits 10.0/10 _(FTS5 (bm25))_ |
| C2 Vector Search | ok ⚠️ | p50 34.36 ms, p95 38.62 ms, recall@10 1.0 _(sqlite-vec extension (exact brute-force search))_ |
| D1 Concurrency | ok | best 245,391 ops/s @ 1 threads; @max threads 3,043 ops/s, p95 21.09 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 9,467 ops/s, p95 0.477 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 1,367 MB |
| E2 Memory Usage | ok | idle 48.80 MB, peak 2,759 MB (during D2) |
| E3 Cold Start | ok | 0.001 s _(Embedded: close, reopen the loaded DB file, run the first query)_ |

Result check (hash should match across DBs):
- B2: b2_0=9514cc34, b2_1=e2f8ddad, b2_2=38fa5875, b2_3=8e085705, b2_4=d5471350, b2_5=7fc47965, b2_6=2d78c96c, b2_7=10440927, b2_8=90787882, b2_9=c8137fca
- B3: q1_status=a09d776b, q2_month=4fda69f5, q3_distinct_users=5fff904a, q4_top_products=f07383fe
- B4: j1_country=55e297c0, j2_category=69bd2f58, j3_top_users_in_category=b92fde96
