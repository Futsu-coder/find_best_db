# valkey / L - valkey_L_20261221-232725

- version: Valkey 8.1.13
- dataset: {'users': 1000000, 'products': 100000, 'orders': 10000000} products=amazon
- durability: appendonly yes, appendfsync everysec (may lose up to ~1 second of data)
- limits: 4 CPU / 8 GB per container (size L profile)
- indexes: key = <table>:<id> (hash)
- time: 2026-12-21T16:27:28+00:00 -> 2026-12-21T16:36:26+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok ⚠️ | 66,871 rows/s (load 165.99s + index 0.000s) _(pipelines of 10,000 commands; products without embeddings)_ |
| A2 Single Insert | ok | 12,189 ops/s, p50 0.077 ms, p99 0.169 ms |
| A3 Update / Delete | ok | update 15,101 ops/s (p50 0.063 ms), delete 14,413 ops/s (p50 0.061 ms) |
| B1 Point Lookup | ok | 12,565 ops/s, p50 0.075 ms, p99 0.155 ms |
| B2 Range / Filter | unsupported | a key-value store cannot filter by range without its own secondary index |
| B3 Aggregation | unsupported |  |
| B4 JOIN | unsupported |  |
| C1 Full-text Search | unsupported | needs the valkey-search module (not included in this round) |
| C2 Vector Search | unsupported | needs the valkey-search module (not included in this round) |
| D1 Concurrency | ok | best 12,386 ops/s @ 1 threads; @max threads 5,696 ops/s, p95 14.79 ms, errors 0 _(Point lookups from many threads at once (Python threads; the client may be a bottleneck))_ |
| D2 Mixed Workload 80/20 | ok | 5,621 ops/s, p95 2.93 ms, errors 0 (300s) |
| E1 Storage Footprint | ok | 2,677 MB |
| E2 Memory Usage | ok | idle 3.90 MB, peak 2,250 MB (during D2) |
| E3 Cold Start | ok | 4.03 s _(Time from container start until the first query succeeds (empty DB, includes Docker overhead))_ |
