# duckdb / L - duckdb_L_20261221-224010

- version: DuckDB 2.0.1
- dataset: {'users': 1000000, 'products': 100000, 'orders': 10000000} products=amazon
- durability: default (WAL + fsync on commit)
- limits: 4 CPU / 8 GB per container (size L profile)
- indexes: unique index on orders(id), FTS index on products(name, description) without a stopword list; no vector index
- time: 2026-12-21T15:40:12+00:00 -> 2026-12-21T15:46:55+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 2,436,087 rows/s (load 4.56s + index 11.88s) _(loads straight from Parquet with read_parquet (DuckDB's best practice))_ |
| A2 Single Insert | ok ⚠️ | 494.20 ops/s, p50 1.90 ms, p99 3.65 ms |
| A3 Update / Delete | ok ⚠️ | update 460.50 ops/s (p50 1.84 ms), delete 481.70 ops/s (p50 1.76 ms) |
| B1 Point Lookup | ok | 1,929 ops/s, p50 0.473 ms, p99 1.33 ms |
| B2 Range / Filter | ok | total 89.19 ms over 10 queries (median per query 8.95 ms) |
| B3 Aggregation | ok | total 206.00 ms over 4 queries (median per query 60.64 ms) |
| B4 JOIN | ok | total 278.56 ms over 3 queries (median per query 66.15 ms) |
| C1 Full-text Search | ok ⚠️ | median 20.91 ms/query, avg hits 10.0/10 _(fts extension (BM25, porter stemmer, stopwords=none))_ |
| C2 Vector Search | ok ⚠️ | p50 50.32 ms, p95 56.78 ms, recall@10 1.0 _(array_cosine_distance (exact brute-force search, no index))_ |
| D1 Concurrency | ok | best 3,903 ops/s @ 50 threads; @max threads 3,903 ops/s, p95 19.89 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 2,986 ops/s, p95 8.23 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 479.00 MB |
| E2 Memory Usage | ok | idle 62.20 MB, peak 1,325 MB (during A1) |
| E3 Cold Start | ok | 0.030 s _(Embedded: close, reopen the loaded DB file, run the first query)_ |

Result check (hash should match across DBs):
- B2: b2_0=9514cc34, b2_1=e2f8ddad, b2_2=38fa5875, b2_3=8e085705, b2_4=d5471350, b2_5=7fc47965, b2_6=2d78c96c, b2_7=10440927, b2_8=90787882, b2_9=c8137fca
- B3: q1_status=aedd9575, q2_month=4fda69f5, q3_distinct_users=5fff904a, q4_top_products=f07383fe
- B4: j1_country=55e297c0, j2_category=69bd2f58, j3_top_users_in_category=b92fde96
