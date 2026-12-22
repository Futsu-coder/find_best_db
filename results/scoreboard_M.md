# Scoreboard - size M

Each round uses the DB's newest finished result for that round. ⚠️ = entered, but not its strength / needs an extension / different dataset.
Points: 1st place = number of entrants in that round, then down by 1. Not supported = 0.

## A1 Bulk Insert (rows/s, higher is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | duckdb | 1,662,763 | 8 |
| 2 | clickhouse | 1,522,210 | 7 |
| 3 | sqlite | 491,798 | 6 |
| 4 | postgres | 449,746 | 5 |
| 5 | supabase_rest | 72,842 | 4 |
| 6 | valkey ⚠️ | 67,347 | 3 |
| 7 | opensearch | 60,187 | 2 |
| 8 | qdrant ⚠️ | 14,059 | 1 |

## A2 Single Insert (ops/s, higher is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | valkey | 11,094 | 8 |
| 2 | postgres | 1,582 | 7 |
| 3 | sqlite | 1,283 | 6 |
| 4 | qdrant ⚠️ | 634.30 | 5 |
| 5 | supabase_rest | 590.00 | 4 |
| 6 | duckdb ⚠️ | 489.80 | 3 |
| 7 | opensearch ⚠️ | 356.30 | 2 |
| 8 | clickhouse ⚠️ | 224.10 | 1 |

## A3 Update / Delete (ops/s, higher is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | valkey | 14,706 | 8 |
| 2 | sqlite | 1,976 | 7 |
| 3 | postgres | 1,522 | 6 |
| 4 | qdrant ⚠️ | 871.10 | 5 |
| 5 | supabase_rest | 583.10 | 4 |
| 6 | duckdb ⚠️ | 517.30 | 3 |
| 7 | opensearch ⚠️ | 356.90 | 2 |
| 8 | clickhouse ⚠️ | 18.90 | 1 |

## B1 Point Lookup (ms p50, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | sqlite | 0.005 | 8 |
| 2 | valkey | 0.075 | 7 |
| 3 | postgres | 0.088 | 6 |
| 4 | duckdb | 0.453 | 5 |
| 5 | qdrant ⚠️ | 0.561 | 4 |
| 6 | opensearch | 0.599 | 3 |
| 7 | supabase_rest | 0.930 | 2 |
| 8 | clickhouse | 3.31 | 1 |

## B2 Range / Filter (ms total, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | duckdb | 16.04 | 6 |
| 2 | opensearch | 25.07 | 5 |
| 3 | postgres | 40.88 | 4 |
| 4 | supabase_rest | 53.63 | 3 |
| 5 | sqlite | 57.69 | 2 |
| 6 | clickhouse | 73.41 | 1 |

not supported / no result: qdrant, valkey

## B3 Aggregation (ms total, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | opensearch ⚠️ | 17.33 | 6 |
| 2 | duckdb | 17.44 | 5 |
| 3 | clickhouse | 36.28 | 4 |
| 4 | postgres | 448.20 | 3 |
| 5 | supabase_rest | 577.63 | 2 |
| 6 | sqlite | 1,901 | 1 |

not supported / no result: qdrant, valkey

## B4 JOIN (ms total, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | duckdb | 33.55 | 5 |
| 2 | clickhouse | 68.94 | 4 |
| 3 | postgres | 325.56 | 3 |
| 4 | supabase_rest | 541.96 | 2 |
| 5 | sqlite | 1,549 | 1 |

not supported / no result: opensearch, qdrant, valkey

## C1 Full-text Search (ms median, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | sqlite ⚠️ | 0.076 | 7 |
| 2 | postgres ⚠️ | 0.528 | 6 |
| 3 | qdrant ⚠️ | 0.613 | 5 |
| 4 | supabase_rest ⚠️ | 1.33 | 4 |
| 5 | opensearch | 2.51 | 3 |
| 6 | clickhouse ⚠️ | 8.93 | 2 |
| 7 | duckdb ⚠️ | 11.49 | 1 |

not supported / no result: valkey

## C2 Vector Search (ms p50, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | postgres ⚠️ | 0.505 (recall 0.982) | 7 |
| 2 | supabase_rest ⚠️ | 1.51 (recall 0.984) | 6 |
| 3 | qdrant | 1.88 (recall 1.0) | 5 |
| 4 | opensearch | 2.34 (recall 0.938) | 4 |
| 5 | sqlite ⚠️ | 3.19 (recall 1.0) | 3 |
| 6 | duckdb ⚠️ | 9.22 (recall 1.0) | 2 |
| 7 | clickhouse ⚠️ | 10.89 (recall 1.0) | 1 |

not supported / no result: valkey

## D1 Concurrency (ops/s, higher is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | sqlite | 249,255 | 8 |
| 2 | valkey | 12,370 | 7 |
| 3 | postgres | 11,840 | 6 |
| 4 | duckdb | 3,921 | 5 |
| 5 | qdrant ⚠️ | 3,482 | 4 |
| 6 | opensearch | 2,904 | 3 |
| 7 | supabase_rest | 1,622 | 2 |
| 8 | clickhouse | 782.40 | 1 |

## D2 Mixed Workload 80/20 (ops/s, higher is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | sqlite | 9,607 | 8 |
| 2 | valkey | 5,624 | 7 |
| 3 | postgres | 4,107 | 6 |
| 4 | duckdb | 2,960 | 5 |
| 5 | opensearch | 2,677 | 4 |
| 6 | qdrant ⚠️ | 2,628 | 3 |
| 7 | supabase_rest | 1,612 | 2 |
| 8 | clickhouse | 566.10 | 1 |

## E1 Storage Footprint (MB, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | duckdb | 48.00 | 8 |
| 2 | clickhouse | 104.50 | 7 |
| 3 | opensearch | 119.40 | 6 |
| 4 | sqlite | 136.50 | 5 |
| 5 | valkey | 150.20 | 4 |
| 6 | qdrant | 206.20 | 3 |
| 7 | postgres | 473.50 | 2 |
| 8 | supabase_rest | 521.30 | 1 |

## E2 Memory Usage (MB peak, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | duckdb | 236.80 | 8 |
| 2 | valkey | 273.30 | 7 |
| 3 | postgres | 450.90 | 6 |
| 4 | qdrant | 451.80 | 5 |
| 5 | sqlite | 974.70 | 4 |
| 6 | supabase_rest | 1,483 | 3 |
| 7 | clickhouse | 3,803 | 2 |
| 8 | opensearch | 3,810 | 1 |

## E3 Cold Start (s, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | sqlite | 0.001 | 8 |
| 2 | duckdb | 0.028 | 7 |
| 3 | qdrant | 2.07 | 6 |
| 4 | valkey | 4.02 | 5 |
| 5 | postgres | 4.03 | 4 |
| 6 | supabase_rest | 4.08 | 3 |
| 7 | clickhouse | 4.41 | 2 |
| 8 | opensearch | 13.45 | 1 |

## Total points and strengths

| db | total points | 1st place in |
|---|---|---|
| sqlite | 74 | B1, C1, D1, D2, E3 |
| duckdb | 71 | A1, B2, B4, E1, E2 |
| postgres | 71 | C2 |
| valkey | 56 | A2, A3 |
| qdrant | 46 | - |
| opensearch | 42 | B3 |
| supabase_rest | 42 | - |
| clickhouse | 35 | - |

Note: total points favor DBs that enter many rounds. Use "1st place in" to judge strengths, not just the total.
