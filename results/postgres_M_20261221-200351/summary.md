# postgres / M - postgres_M_20261221-200351

- version: PostgreSQL 17.12 (Debian 17.12-1.pgdg13+1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit | pgvector 1.0.0
- dataset: {'users': 100000, 'products': 10000, 'orders': 1000000} products=amazon
- durability: default (fsync=on, synchronous_commit=on)
- indexes: PK id, orders(status, created_at), GIN tsvector, HNSW pgvector
- time: 2026-12-21T13:03:53+00:00 -> 2026-12-21T13:10:09+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 449,746 rows/s (load 2.47s + index 3.76s) _(COPY (CSV) for users/orders, then indexes after loading)_ |
| A2 Single Insert | ok | 1,582 ops/s, p50 0.588 ms, p99 1.65 ms |
| A3 Update / Delete | ok | update 1,434 ops/s (p50 0.651 ms), delete 1,623 ops/s (p50 0.571 ms) |
| B1 Point Lookup | ok | 10,427 ops/s, p50 0.088 ms, p99 0.231 ms |
| B2 Range / Filter | ok | total 40.88 ms over 10 queries (median per query 2.06 ms) |
| B3 Aggregation | ok | total 448.20 ms over 4 queries (median per query 82.59 ms) |
| B4 JOIN | ok | total 325.56 ms over 3 queries (median per query 80.74 ms) |
| C1 Full-text Search | ok ⚠️ | median 0.528 ms/query, avg hits 10.0/10 _(tsvector + GIN (ts_rank))_ |
| C2 Vector Search | ok ⚠️ | p50 0.505 ms, p95 0.816 ms, recall@10 0.982 _(pgvector HNSW (cosine))_ |
| D1 Concurrency | ok | best 11,840 ops/s @ 1 threads; @max threads 4,170 ops/s, p95 17.54 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 4,107 ops/s, p95 3.62 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 473.50 MB |
| E2 Memory Usage | ok | idle 104.90 MB, peak 450.90 MB (during D1) |
| E3 Cold Start | ok | 4.03 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |

Result check (hash should match across DBs):
- B2: b2_0=ab24c0d8, b2_1=5cac8ae8, b2_2=3b7e75b6, b2_3=e96c6153, b2_4=3bcee56c, b2_5=913ac9aa, b2_6=5f0d2fa0, b2_7=cc8cc3fc, b2_8=109ec294, b2_9=f11c4a6a
- B3: q1_status=11be3027, q2_month=bf447631, q3_distinct_users=35b9f2bc, q4_top_products=f8eb0d13
- B4: j1_country=a02a3b98, j2_category=bf170d34, j3_top_users_in_category=9e5be988
