# postgres / S - postgres_S_20261220-143926

- version: PostgreSQL 17.12 (Debian 17.12-1.pgdg13+1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit | pgvector 1.0.0
- dataset: {'users': 10000, 'products': 1000, 'orders': 100000} products=amazon
- durability: default (fsync=on, synchronous_commit=on)
- indexes: PK id, orders(status, created_at), GIN tsvector, HNSW pgvector
- time: 2026-12-20T07:39:28+00:00 -> 2026-12-20T07:41:32+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 315,660 rows/s (load 0.350s + index 0.450s) _(COPY (CSV) for users/orders, then indexes after loading)_ |
| A2 Single Insert | ok | 1,726 ops/s, p50 0.555 ms, p99 0.934 ms |
| A3 Update / Delete | ok | update 1,675 ops/s (p50 0.569 ms), delete 1,633 ops/s (p50 0.577 ms) |
| B1 Point Lookup | ok | 11,408 ops/s, p50 0.082 ms, p99 0.191 ms |
| B2 Range / Filter | ok | total 3.65 ms over 10 queries (median per query 0.241 ms) |
| B3 Aggregation | ok | total 50.56 ms over 4 queries (median per query 10.71 ms) |
| B4 JOIN | ok | total 47.99 ms over 3 queries (median per query 17.07 ms) |
| C1 Full-text Search | ok ⚠️ | median 0.157 ms/query, avg hits 9.3/10 _(tsvector + GIN (ts_rank))_ |
| C2 Vector Search | ok ⚠️ | p50 1.45 ms, p95 2.16 ms, recall@10 1.0 _(pgvector HNSW (cosine))_ |
| D1 Concurrency | ok | best 11,754 ops/s @ 1 threads; @max threads 4,204 ops/s, p95 17.49 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 4,096 ops/s, p95 3.64 ms, errors 0 (60s) |
| E1 Storage Footprint | ok | 101.00 MB |
| E2 Memory Usage | ok | idle 102.70 MB, peak 228.20 MB (during D1) |
| E3 Cold Start | ok | 4.08 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |

Result check (hash should match across DBs):
- B2: b2_0=a8b5eef2, b2_1=0bce3bcd, b2_2=91f959fa, b2_3=14da5b1e, b2_4=d94e529d, b2_5=936366e1, b2_6=cbc31003, b2_7=187f1416, b2_8=8bd9826e, b2_9=c1e54990
- B3: q1_status=13796998, q2_month=a5a2508b, q3_distinct_users=7b40ad9b, q4_top_products=fcc4052e
- B4: j1_country=d71ee230, j2_category=88a2bd41, j3_top_users_in_category=bb7d2350
