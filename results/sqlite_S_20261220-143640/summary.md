# sqlite / S - sqlite_S_20261220-143640

- version: SQLite 3.46.1, sqlite-vec v0.1.9
- dataset: {'users': 10000, 'products': 1000, 'orders': 100000} products=amazon
- durability: journal_mode=WAL, synchronous=FULL (fsync on every commit)
- indexes: PK id on every table, orders(status, created_at), FTS5 on products(name, description), vec0 for embedding
- time: 2026-12-20T07:36:43+00:00 -> 2026-12-20T07:38:44+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 446,353 rows/s (load 0.250s + index 0.100s) |
| A2 Single Insert | ok | 1,310 ops/s, p50 0.481 ms, p99 1.82 ms |
| A3 Update / Delete | ok | update 2,032 ops/s (p50 0.435 ms), delete 2,069 ops/s (p50 0.418 ms) |
| B1 Point Lookup | ok | 224,151 ops/s, p50 0.004 ms, p99 0.014 ms |
| B2 Range / Filter | ok | total 2.43 ms over 10 queries (median per query 0.102 ms) |
| B3 Aggregation | ok | total 97.13 ms over 4 queries (median per query 25.69 ms) |
| B4 JOIN | ok | total 95.45 ms over 3 queries (median per query 33.72 ms) |
| C1 Full-text Search | ok ⚠️ | median 0.018 ms/query, avg hits 8.0/10 _(FTS5 (bm25))_ |
| C2 Vector Search | ok ⚠️ | p50 0.297 ms, p95 0.355 ms, recall@10 1.0 _(sqlite-vec extension (exact brute-force search))_ |
| D1 Concurrency | ok | best 259,535 ops/s @ 1 threads; @max threads 3,023 ops/s, p95 21.19 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 9,667 ops/s, p95 0.469 ms, errors 0 (60s) |
| E1 Storage Footprint | ok | 13.50 MB |
| E2 Memory Usage | ok | idle 36.40 MB, peak 501.70 MB (during D1) |
| E3 Cold Start | ok | 0.001 s _(Embedded: close, reopen the loaded DB file, run the first query)_ |

Result check (hash should match across DBs):
- B2: b2_0=a8b5eef2, b2_1=0bce3bcd, b2_2=91f959fa, b2_3=14da5b1e, b2_4=d94e529d, b2_5=936366e1, b2_6=cbc31003, b2_7=187f1416, b2_8=8bd9826e, b2_9=c1e54990
- B3: q1_status=13796998, q2_month=a5a2508b, q3_distinct_users=7b40ad9b, q4_top_products=fcc4052e
- B4: j1_country=d71ee230, j2_category=88a2bd41, j3_top_users_in_category=bb7d2350
