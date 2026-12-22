# postgres / L - postgres_L_20261221-224726

- version: PostgreSQL 17.12 (Debian 17.12-1.pgdg13+1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit | pgvector 1.0.0
- dataset: {'users': 1000000, 'products': 100000, 'orders': 10000000} products=amazon
- durability: default (fsync=on, synchronous_commit=on)
- limits: 4 CPU / 8 GB per container (size L profile)
- indexes: PK id, orders(status, created_at), GIN tsvector, HNSW pgvector
- time: 2026-12-21T15:47:28+00:00 -> 2026-12-21T15:55:33+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 502,764 rows/s (load 22.08s + index 39.23s) _(COPY (CSV) for users/orders, then indexes after loading)_ |
| A2 Single Insert | ok | 1,568 ops/s, p50 0.608 ms, p99 1.05 ms |
| A3 Update / Delete | ok | update 1,510 ops/s (p50 0.617 ms), delete 1,486 ops/s (p50 0.626 ms) |
| B1 Point Lookup | ok | 8,662 ops/s, p50 0.105 ms, p99 0.236 ms |
| B2 Range / Filter | ok | total 550.62 ms over 10 queries (median per query 34.80 ms) |
| B3 Aggregation | ok | total 4,869 ms over 4 queries (median per query 1,213 ms) |
| B4 JOIN | ok | total 3,383 ms over 3 queries (median per query 1,066 ms) |
| C1 Full-text Search | ok ⚠️ | median 7.12 ms/query, avg hits 10.0/10 _(tsvector + GIN (ts_rank))_ |
| C2 Vector Search | ok ⚠️ | p50 0.531 ms, p95 0.866 ms, recall@10 0.964 _(pgvector HNSW (cosine))_ |
| D1 Concurrency | ok | best 11,709 ops/s @ 1 threads; @max threads 4,196 ops/s, p95 17.61 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 4,085 ops/s, p95 3.66 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 4,283 MB |
| E2 Memory Usage | ok | idle 114.30 MB, peak 3,213 MB (during B4) |
| E3 Cold Start | ok | 4.02 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |

Result check (hash should match across DBs):
- B2: b2_0=9514cc34, b2_1=e2f8ddad, b2_2=38fa5875, b2_3=8e085705, b2_4=d5471350, b2_5=7fc47965, b2_6=2d78c96c, b2_7=10440927, b2_8=90787882, b2_9=c8137fca
- B3: q1_status=aedd9575, q2_month=4fda69f5, q3_distinct_users=5fff904a, q4_top_products=f07383fe
- B4: j1_country=55e297c0, j2_category=69bd2f58, j3_top_users_in_category=b92fde96
