# supabase_rest / L - supabase_rest_L_20261221-230007

- version: PostgreSQL 17.12 (Debian 17.12-1.pgdg13+1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit | pgvector 1.0.0 | postgrest/12.2.3
- dataset: {'users': 1000000, 'products': 100000, 'orders': 10000000} products=amazon
- durability: same as postgres (fsync=on, synchronous_commit=on)
- limits: 4 CPU / 8 GB per container (size L profile)
- indexes: PK id, orders(status, created_at), GIN tsvector, HNSW pgvector
- time: 2026-12-21T16:00:09+00:00 -> 2026-12-21T16:11:22+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 77,199 rows/s (load 143.78s + index 37.90s) _(POST JSON in batches of 5,000 rows through the REST API, then indexes over SQL)_ |
| A2 Single Insert | ok | 525.50 ops/s, p50 1.72 ms, p99 4.71 ms |
| A3 Update / Delete | ok | update 496.60 ops/s (p50 1.84 ms), delete 525.10 ops/s (p50 1.74 ms) |
| B1 Point Lookup | ok | 1,026 ops/s, p50 0.934 ms, p99 1.54 ms |
| B2 Range / Filter | ok | total 501.10 ms over 10 queries (median per query 29.80 ms) _(RPC function)_ |
| B3 Aggregation | ok | total 6,582 ms over 4 queries (median per query 1,767 ms) _(RPC function)_ |
| B4 JOIN | ok | total 9,559 ms over 3 queries (median per query 3,758 ms) _(RPC function)_ |
| C1 Full-text Search | ok ⚠️ | median 7.55 ms/query, avg hits 10.0/10 _(RPC + tsvector/GIN)_ |
| C2 Vector Search | ok ⚠️ | p50 1.58 ms, p95 2.24 ms, recall@10 0.948 _(RPC + pgvector HNSW)_ |
| D1 Concurrency | ok | best 1,610 ops/s @ 10 threads; @max threads 1,570 ops/s, p95 79.50 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 1,603 ops/s, p95 13.79 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 4,794 MB |
| E2 Memory Usage | ok | idle 110.50 MB, peak 3,170 MB (during A1) |
| E3 Cold Start | ok | 4.08 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |

Result check (hash should match across DBs):
- B2: b2_0=9514cc34, b2_1=e2f8ddad, b2_2=38fa5875, b2_3=8e085705, b2_4=d5471350, b2_5=7fc47965, b2_6=2d78c96c, b2_7=10440927, b2_8=90787882, b2_9=c8137fca
- B3: q1_status=6b2713b9, q2_month=4fda69f5, q3_distinct_users=5fff904a, q4_top_products=f07383fe
- B4: j1_country=55e297c0, j2_category=88dc4f37, j3_top_users_in_category=b92fde96
