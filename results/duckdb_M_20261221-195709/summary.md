# duckdb / M - duckdb_M_20261221-195709

- version: DuckDB 2.0.1
- dataset: {'users': 100000, 'products': 10000, 'orders': 1000000} products=amazon
- durability: default (WAL + fsync on commit)
- indexes: unique index on orders(id), FTS index on products(name, description) without a stopword list; no vector index
- time: 2026-12-21T12:57:11+00:00 -> 2026-12-21T13:03:20+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 1,662,763 rows/s (load 0.670s + index 1.28s) _(loads straight from Parquet with read_parquet (DuckDB's best practice))_ |
| A2 Single Insert | ok ⚠️ | 489.80 ops/s, p50 1.93 ms, p99 3.66 ms |
| A3 Update / Delete | ok ⚠️ | update 523.10 ops/s (p50 1.79 ms), delete 512.00 ops/s (p50 1.75 ms) |
| B1 Point Lookup | ok | 2,147 ops/s, p50 0.453 ms, p99 0.721 ms |
| B2 Range / Filter | ok | total 16.04 ms over 10 queries (median per query 1.62 ms) |
| B3 Aggregation | ok | total 17.44 ms over 4 queries (median per query 4.59 ms) |
| B4 JOIN | ok | total 33.55 ms over 3 queries (median per query 6.34 ms) |
| C1 Full-text Search | ok ⚠️ | median 11.49 ms/query, avg hits 10.0/10 _(fts extension (BM25, porter stemmer, stopwords=none))_ |
| C2 Vector Search | ok ⚠️ | p50 9.22 ms, p95 10.48 ms, recall@10 1.0 _(array_cosine_distance (exact brute-force search, no index))_ |
| D1 Concurrency | ok | best 3,921 ops/s @ 50 threads; @max threads 3,921 ops/s, p95 19.81 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 2,960 ops/s, p95 8.27 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 48.00 MB |
| E2 Memory Usage | ok | idle 52.20 MB, peak 236.80 MB (during A1) |
| E3 Cold Start | ok | 0.028 s _(Embedded: close, reopen the loaded DB file, run the first query)_ |

Result check (hash should match across DBs):
- B2: b2_0=ab24c0d8, b2_1=5cac8ae8, b2_2=3b7e75b6, b2_3=e96c6153, b2_4=3bcee56c, b2_5=913ac9aa, b2_6=5f0d2fa0, b2_7=cc8cc3fc, b2_8=109ec294, b2_9=f11c4a6a
- B3: q1_status=11be3027, q2_month=bf447631, q3_distinct_users=35b9f2bc, q4_top_products=f8eb0d13
- B4: j1_country=a02a3b98, j2_category=bf170d34, j3_top_users_in_category=9e5be988
