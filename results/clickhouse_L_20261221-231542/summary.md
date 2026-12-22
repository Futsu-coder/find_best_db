# clickhouse / L - clickhouse_L_20261221-231542

- version: ClickHouse 25.8.33.6
- dataset: {'users': 1000000, 'products': 100000, 'orders': 10000000} products=amazon
- durability: default (fsync_after_insert=0 - does not fsync after each insert)
- limits: 4 CPU / 8 GB per container (size L profile)
- indexes: ORDER BY id, skip index minmax(created_at), set(status)
- time: 2026-12-21T16:15:44+00:00 -> 2026-12-21T16:25:34+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 2,552,896 rows/s (load 4.35s + index 2.01s) _(insert_arrow in batches of 100,000 rows)_ |
| A2 Single Insert | ok ⚠️ | 262.90 ops/s, p50 3.68 ms, p99 5.46 ms _(one INSERT per row (not ClickHouse's style - it prefers batches))_ |
| A3 Update / Delete | ok ⚠️ | update 1.60 ops/s (p50 629.41 ms), delete 9.40 ops/s (p50 104.43 ms) _(ALTER TABLE UPDATE (mutations_sync=1) + lightweight DELETE)_ |
| B1 Point Lookup | ok | 344.70 ops/s, p50 2.83 ms, p99 4.13 ms |
| B2 Range / Filter | ok | total 254.85 ms over 10 queries (median per query 24.97 ms) |
| B3 Aggregation | ok | total 237.80 ms over 4 queries (median per query 58.86 ms) |
| B4 JOIN | ok | total 620.39 ms over 3 queries (median per query 205.93 ms) |
| C1 Full-text Search | ok ⚠️ | median 8.19 ms/query, avg hits 10.0/10 _(hasToken() without a text index (scans the column))_ |
| C2 Vector Search | ok ⚠️ | p50 57.92 ms, p95 69.27 ms, recall@10 1.0 _(cosineDistance() brute force (exact))_ |
| D1 Concurrency | ok | best 832.20 ops/s @ 10 threads; @max threads 591.60 ops/s, p95 183.00 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 618.50 ops/s, p95 37.12 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 1,430 MB |
| E2 Memory Usage | ok | idle 319.60 MB, peak 4,562 MB (during D2) |
| E3 Cold Start | ok | 4.43 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |

Result check (hash should match across DBs):
- B2: b2_0=9514cc34, b2_1=e2f8ddad, b2_2=38fa5875, b2_3=8e085705, b2_4=d5471350, b2_5=7fc47965, b2_6=2d78c96c, b2_7=10440927, b2_8=90787882, b2_9=c8137fca
- B3: q1_status=aedd9575, q2_month=4fda69f5, q3_distinct_users=5fff904a, q4_top_products=f07383fe
- B4: j1_country=55e297c0, j2_category=69bd2f58, j3_top_users_in_category=b92fde96
