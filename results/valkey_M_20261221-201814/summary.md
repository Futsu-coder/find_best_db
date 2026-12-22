# valkey / M - valkey_M_20261221-201814

- version: Valkey 8.1.13
- dataset: {'users': 100000, 'products': 10000, 'orders': 1000000} products=amazon
- durability: appendonly yes, appendfsync everysec (may lose up to ~1 second of data)
- indexes: key = <table>:<id> (hash)
- time: 2026-12-21T13:18:17+00:00 -> 2026-12-21T13:24:38+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok ⚠️ | 67,347 rows/s (load 16.48s + index 0.000s) _(pipelines of 10,000 commands; products without embeddings)_ |
| A2 Single Insert | ok | 11,094 ops/s, p50 0.084 ms, p99 0.202 ms |
| A3 Update / Delete | ok | update 14,534 ops/s (p50 0.063 ms), delete 14,710 ops/s (p50 0.066 ms) |
| B1 Point Lookup | ok | 12,286 ops/s, p50 0.075 ms, p99 0.175 ms |
| B2 Range / Filter | unsupported | a key-value store cannot filter by range without its own secondary index |
| B3 Aggregation | unsupported |  |
| B4 JOIN | unsupported |  |
| C1 Full-text Search | unsupported | needs the valkey-search module (not included in this round) |
| C2 Vector Search | unsupported | needs the valkey-search module (not included in this round) |
| D1 Concurrency | ok | best 12,370 ops/s @ 1 threads; @max threads 5,665 ops/s, p95 14.86 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 5,624 ops/s, p95 2.92 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 150.20 MB |
| E2 Memory Usage | ok | idle 4.00 MB, peak 273.30 MB (during D2) |
| E3 Cold Start | ok | 4.02 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |
