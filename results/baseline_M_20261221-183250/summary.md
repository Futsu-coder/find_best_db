# sqlite / M - baseline_M_20261221-183250

- version: SQLite 3.46.1, sqlite-vec v0.1.9
- dataset: {'users': 100000, 'products': 10000, 'orders': 1000000} products=amazon
- durability: journal_mode=WAL, synchronous=FULL (fsync on every commit)
- indexes: PK id on every table, orders(status, created_at), FTS5 on products(name, description), vec0 for embedding
- time: 2026-12-21T11:32:52+00:00 -> 2026-12-21T11:33:07+00:00

| round | status | result |
|---|---|---|
| A1 Bulk Insert | ok | 479,314 rows/s (load 2.32s + index 1.14s) |
| A2 | not run | |
| A3 | not run | |
| B1 Point Lookup | ok | 201,671 ops/s, p50 0.005 ms, p99 0.010 ms |
| B2 | not run | |
| B3 | not run | |
| B4 | not run | |
| C1 | not run | |
| C2 | not run | |
| D1 | not run | |
| D2 | not run | |
| E1 | not run | |
| E2 Memory Usage | ok | idle 41.40 MB, peak 654.50 MB (during A1) |
| E3 | not run | |
