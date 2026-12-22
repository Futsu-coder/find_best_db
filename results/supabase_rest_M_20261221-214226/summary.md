# supabase_rest / M - supabase_rest_M_20261221-214226

- version: PostgreSQL 17.12 (Debian 17.12-1.pgdg13+1) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit | pgvector 1.0.0 | postgrest/12.2.3
- dataset: {'users': 100000, 'products': 10000, 'orders': 1000000} products=amazon
- durability: same as postgres (fsync=on, synchronous_commit=on)
- indexes: PK id, orders(status, created_at), GIN tsvector, HNSW pgvector
- time: 2026-12-21T14:42:29+00:00 -> 2026-12-21T14:43:10+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 73,038 rows/s (load 15.20s + index 4.04s) _(POST JSON in batches of 5,000 rows through the REST API, then indexes over SQL)_ |
| A2 | not run | |
| A3 | not run | |
| B1 | not run | |
| B2 | not run | |
| B3 Aggregation | ok | total 593.97 ms over 4 queries (median per query 114.98 ms) _(RPC function)_ |
| B4 | not run | |
| C1 | not run | |
| C2 | not run | |
| D1 | not run | |
| D2 | not run | |
| E1 | not run | |
| E2 Memory Usage | ok | idle 125.90 MB, peak 1,524 MB (during A1) |
| E3 | not run | |

Result check (hash should match across DBs):
- B3: q1_status=11be3027, q2_month=bf447631, q3_distinct_users=35b9f2bc, q4_top_products=f8eb0d13
