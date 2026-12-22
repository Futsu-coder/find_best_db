# Scoreboard - size L

Resource limits: 4 CPU / 8 GB per container (size L profile)

Each round uses the DB's newest finished result for that round. ⚠️ = entered, but not its strength / needs an extension / different dataset.
Points: 1st place = number of entrants in that round, then down by 1. Not supported = 0.

## A1 Bulk Insert (rows/s, higher is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | clickhouse | 2,552,896 | 8 |
| 2 | duckdb | 2,436,087 | 7 |
| 3 | postgres | 502,764 | 6 |
| 4 | sqlite | 494,939 | 5 |
| 5 | supabase_rest | 77,199 | 4 |
| 6 | valkey ⚠️ | 66,871 | 3 |
| 7 | opensearch | 63,184 | 2 |
| 8 | qdrant ⚠️ | 11,925 | 1 |

## A2 Single Insert (ops/s, higher is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | valkey | 12,189 | 8 |
| 2 | postgres | 1,568 | 7 |
| 3 | sqlite | 1,368 | 6 |
| 4 | qdrant ⚠️ | 548.30 | 5 |
| 5 | supabase_rest | 525.50 | 4 |
| 6 | duckdb ⚠️ | 494.20 | 3 |
| 7 | opensearch ⚠️ | 314.90 | 2 |
| 8 | clickhouse ⚠️ | 262.90 | 1 |

## A3 Update / Delete (ops/s, higher is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | valkey | 14,706 | 8 |
| 2 | sqlite | 1,908 | 7 |
| 3 | postgres | 1,497 | 6 |
| 4 | qdrant ⚠️ | 790.50 | 5 |
| 5 | supabase_rest | 510.50 | 4 |
| 6 | duckdb ⚠️ | 470.80 | 3 |
| 7 | opensearch ⚠️ | 348.80 | 2 |
| 8 | clickhouse ⚠️ | 4.00 | 1 |

## B1 Point Lookup (ms p50, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | sqlite | 0.005 | 8 |
| 2 | valkey | 0.075 | 7 |
| 3 | postgres | 0.105 | 6 |
| 4 | duckdb | 0.473 | 5 |
| 5 | qdrant ⚠️ | 0.560 | 4 |
| 6 | opensearch | 0.563 | 3 |
| 7 | supabase_rest | 0.934 | 2 |
| 8 | clickhouse | 2.83 | 1 |

## B2 Range / Filter (ms total, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | opensearch | 25.49 | 6 |
| 2 | duckdb | 89.19 | 5 |
| 3 | clickhouse | 254.85 | 4 |
| 4 | supabase_rest | 501.10 | 3 |
| 5 | postgres | 550.62 | 2 |
| 6 | sqlite | 1,439 | 1 |

not supported / no result: qdrant, valkey

## B3 Aggregation (ms total, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | opensearch ⚠️ | 16.25 | 6 |
| 2 | duckdb | 206.00 | 5 |
| 3 | clickhouse | 237.80 | 4 |
| 4 | postgres | 4,869 | 3 |
| 5 | supabase_rest | 6,582 | 2 |
| 6 | sqlite | 37,828 | 1 |

not supported / no result: qdrant, valkey

## B4 JOIN (ms total, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | duckdb | 278.56 | 5 |
| 2 | clickhouse | 620.39 | 4 |
| 3 | postgres | 3,383 | 3 |
| 4 | supabase_rest | 9,559 | 2 |
| 5 | sqlite | 30,588 | 1 |

not supported / no result: opensearch, qdrant, valkey

## C1 Full-text Search (ms median, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | sqlite ⚠️ | 0.538 | 7 |
| 2 | qdrant ⚠️ | 0.636 | 6 |
| 3 | opensearch | 2.48 | 5 |
| 4 | postgres ⚠️ | 7.12 | 4 |
| 5 | supabase_rest ⚠️ | 7.55 | 3 |
| 6 | clickhouse ⚠️ | 8.19 | 2 |
| 7 | duckdb ⚠️ | 20.91 | 1 |

not supported / no result: valkey

## C2 Vector Search (ms p50, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | postgres ⚠️ | 0.531 (recall 0.964) | 7 |
| 2 | supabase_rest ⚠️ | 1.58 (recall 0.948) | 6 |
| 3 | qdrant | 1.80 (recall 0.996) | 5 |
| 4 | opensearch | 2.93 (recall 0.876) | 4 |
| 5 | sqlite ⚠️ | 34.36 (recall 1.0) | 3 |
| 6 | duckdb ⚠️ | 50.32 (recall 1.0) | 2 |
| 7 | clickhouse ⚠️ | 57.92 (recall 1.0) | 1 |

not supported / no result: valkey

## D1 Concurrency (ops/s, higher is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | sqlite | 245,391 | 8 |
| 2 | valkey | 12,386 | 7 |
| 3 | postgres | 11,709 | 6 |
| 4 | duckdb | 3,903 | 5 |
| 5 | qdrant ⚠️ | 3,477 | 4 |
| 6 | opensearch | 2,908 | 3 |
| 7 | supabase_rest | 1,610 | 2 |
| 8 | clickhouse | 832.20 | 1 |

## D2 Mixed Workload 80/20 (ops/s, higher is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | sqlite | 9,467 | 8 |
| 2 | valkey | 5,621 | 7 |
| 3 | postgres | 4,085 | 6 |
| 4 | duckdb | 2,986 | 5 |
| 5 | opensearch | 2,638 | 4 |
| 6 | qdrant ⚠️ | 2,178 | 3 |
| 7 | supabase_rest | 1,603 | 2 |
| 8 | clickhouse | 618.50 | 1 |

## E1 Storage Footprint (MB, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | qdrant | 444.20 | 8 |
| 2 | duckdb | 479.00 | 7 |
| 3 | opensearch | 1,230 | 6 |
| 4 | sqlite | 1,367 | 5 |
| 5 | clickhouse | 1,430 | 4 |
| 6 | valkey | 2,677 | 3 |
| 7 | postgres | 4,283 | 2 |
| 8 | supabase_rest | 4,794 | 1 |

## E2 Memory Usage (MB peak, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | qdrant | 503.30 | 8 |
| 2 | duckdb | 1,325 | 7 |
| 3 | valkey | 2,250 | 6 |
| 4 | sqlite | 2,759 | 5 |
| 5 | supabase_rest | 3,170 | 4 |
| 6 | postgres | 3,213 | 3 |
| 7 | clickhouse | 4,562 | 2 |
| 8 | opensearch | 4,908 | 1 |

## E3 Cold Start (s, lower is better)
| rank | db | value | points |
|---|---|---|---|
| 1 | sqlite | 0.001 | 8 |
| 2 | duckdb | 0.030 | 7 |
| 3 | qdrant | 2.08 | 6 |
| 4 | postgres | 4.02 | 5 |
| 5 | valkey | 4.03 | 4 |
| 6 | supabase_rest | 4.08 | 3 |
| 7 | clickhouse | 4.43 | 2 |
| 8 | opensearch | 14.73 | 1 |

## Total points and strengths

| db | total points | 1st place in |
|---|---|---|
| sqlite | 73 | B1, C1, D1, D2, E3 |
| duckdb | 67 | B4 |
| postgres | 66 | C2 |
| qdrant | 55 | E1, E2 |
| valkey | 53 | A2, A3 |
| opensearch | 45 | B2, B3 |
| supabase_rest | 42 | - |
| clickhouse | 36 | A1 |

Note: total points favor DBs that enter many rounds. Use "1st place in" to judge strengths, not just the total.
