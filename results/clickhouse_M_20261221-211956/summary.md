# clickhouse / M - clickhouse_M_20261221-211956

- version: ClickHouse 25.8.33.6
- dataset: {'users': 100000, 'products': 10000, 'orders': 1000000} products=amazon
- durability: default (fsync_after_insert=0 - does not fsync after each insert)
- indexes: ORDER BY id, skip index minmax(created_at), set(status)
- time: 2026-12-21T14:19:59+00:00 -> 2026-12-21T14:27:13+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 1,522,210 rows/s (load 0.730s + index 0.240s) _(insert_arrow in batches of 100,000 rows)_ |
| A2 Single Insert | ok ⚠️ | 224.10 ops/s, p50 4.30 ms, p99 6.54 ms _(one INSERT per row (not ClickHouse's style - it prefers batches))_ |
| A3 Update / Delete | ok ⚠️ | update 12.30 ops/s (p50 79.98 ms), delete 41.10 ops/s (p50 23.95 ms) _(ALTER TABLE UPDATE (mutations_sync=1) + lightweight DELETE)_ |
| B1 Point Lookup | ok | 295.80 ops/s, p50 3.31 ms, p99 4.80 ms |
| B2 Range / Filter | ok | total 73.41 ms over 10 queries (median per query 7.33 ms) |
| B3 Aggregation | ok | total 36.28 ms over 4 queries (median per query 8.03 ms) |
| B4 JOIN | ok | total 68.94 ms over 3 queries (median per query 24.98 ms) |
| C1 Full-text Search | ok ⚠️ | median 8.93 ms/query, avg hits 10.0/10 _(hasToken() without a text index (scans the column))_ |
| C2 Vector Search | ok ⚠️ | p50 10.89 ms, p95 12.27 ms, recall@10 1.0 _(cosineDistance() brute force (exact))_ |
| D1 Concurrency | ok | best 782.40 ops/s @ 10 threads; @max threads 571.80 ops/s, p95 184.71 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 566.10 ops/s, p95 41.15 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 104.50 MB |
| E2 Memory Usage | ok | idle 313.40 MB, peak 3,803 MB (during D2) |
| E3 Cold Start | ok | 4.41 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |

Result check (hash should match across DBs):
- B2: b2_0=ab24c0d8, b2_1=5cac8ae8, b2_2=3b7e75b6, b2_3=e96c6153, b2_4=3bcee56c, b2_5=913ac9aa, b2_6=5f0d2fa0, b2_7=cc8cc3fc, b2_8=109ec294, b2_9=f11c4a6a
- B3: q1_status=11be3027, q2_month=bf447631, q3_distinct_users=35b9f2bc, q4_top_products=f8eb0d13
- B4: j1_country=a02a3b98, j2_category=bf170d34, j3_top_users_in_category=9e5be988
