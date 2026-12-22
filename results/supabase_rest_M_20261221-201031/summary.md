# supabase_rest / M - supabase_rest_M_20261221-201031

- version: PostgreSQL 17.12 (Debian 17.12-1.pgdg13+1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit | pgvector 1.0.0 | postgrest/12.2.3
- dataset: {'users': 100000, 'products': 10000, 'orders': 1000000} products=amazon
- durability: same as postgres (fsync=on, synchronous_commit=on)
- indexes: PK id, orders(status, created_at), GIN tsvector, HNSW pgvector
- time: 2026-12-21T13:10:33+00:00 -> 2026-12-21T13:17:11+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 72,842 rows/s (load 15.24s + index 3.82s) _(POST JSON in batches of 5,000 rows through the REST API, then indexes over SQL)_ |
| A2 Single Insert | ok | 590.00 ops/s, p50 1.51 ms, p99 4.66 ms |
| A3 Update / Delete | ok | update 577.90 ops/s (p50 1.59 ms), delete 588.10 ops/s (p50 1.50 ms) |
| B1 Point Lookup | ok | 1,020 ops/s, p50 0.930 ms, p99 1.65 ms |
| B2 Range / Filter | ok | total 53.63 ms over 10 queries (median per query 3.71 ms) _(RPC function)_ |
| B3 Aggregation | ok | total 577.63 ms over 4 queries (median per query 114.53 ms) _(RPC function)_ |
| B4 JOIN | ok | total 541.96 ms over 3 queries (median per query 178.55 ms) _(RPC function)_ |
| C1 Full-text Search | ok ⚠️ | median 1.33 ms/query, avg hits 10.0/10 _(RPC + tsvector/GIN)_ |
| C2 Vector Search | ok ⚠️ | p50 1.51 ms, p95 2.02 ms, recall@10 0.984 _(RPC + pgvector HNSW)_ |
| D1 Concurrency | ok | best 1,622 ops/s @ 10 threads; @max threads 1,566 ops/s, p95 79.79 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 1,612 ops/s, p95 13.82 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 521.30 MB |
| E2 Memory Usage | ok | idle 99.80 MB, peak 1,483 MB (during A1) |
| E3 Cold Start | ok | 4.08 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |

Result check (hash should match across DBs):
- B2: b2_0=ab24c0d8, b2_1=5cac8ae8, b2_2=3b7e75b6, b2_3=e96c6153, b2_4=3bcee56c, b2_5=913ac9aa, b2_6=5f0d2fa0, b2_7=cc8cc3fc, b2_8=109ec294, b2_9=f11c4a6a
- B3: q1_status=11be3027, q2_month=bf447631, q3_distinct_users=35b9f2bc, q4_top_products=c7597117
- B4: j1_country=a02a3b98, j2_category=bf170d34, j3_top_users_in_category=9e5be988
