"""Shared settings: dataset sizes, round parameters, paths."""
import os

SEED = 42
EMBED_DIM = 384
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

SIZES = {
    "S": {"users": 10_000, "products": 1_000, "orders": 100_000},
    "M": {"users": 100_000, "products": 10_000, "orders": 1_000_000},
    "L": {"users": 1_000_000, "products": 100_000, "orders": 10_000_000},
}

STATUSES = ["completed", "shipped", "pending", "cancelled"]
STATUS_WEIGHTS = [0.70, 0.15, 0.10, 0.05]

# Order of the rounds inside one DB run (all DBs use the same order).
# Reads run before writes so every DB reads exactly the same data.
ROUND_ORDER = ["E3", "A1", "E1", "B1", "B2", "B3", "B4", "C1", "C2", "A2", "A3", "D1", "D2"]

ROUND_NAMES = {
    "A1": "Bulk Insert",
    "A2": "Single Insert",
    "A3": "Update / Delete",
    "B1": "Point Lookup",
    "B2": "Range / Filter",
    "B3": "Aggregation",
    "B4": "JOIN",
    "C1": "Full-text Search",
    "C2": "Vector Search",
    "D1": "Concurrency",
    "D2": "Mixed Workload 80/20",
    "E1": "Storage Footprint",
    "E2": "Memory Usage",
    "E3": "Cold Start",
}

# Round parameters
PARAMS = {
    "point_ops": 2000,          # B1: number of lookups
    "insert_ops": 1000,         # A2
    "update_ops": 500,          # A3 updates
    "delete_ops": 500,          # A3 deletes
    "op_time_budget_s": 120,    # stop a per-op round early once this much time has passed (protects slow DBs)
    "query_repeats": 5,         # B2-C2: warm repeats after the first run
    "b2_queries": 10,
    "fts_terms": 20,
    "vector_queries": 50,
    "knn_k": 10,
    "d1_levels": [1, 10, 50],
    "d1_seconds": 15,
    "d2_threads": 10,
    "d2_seconds": {"S": 60, "M": 300, "L": 300},
    "idle_seconds": 10,         # wait before A1 so E2 can sample idle memory
}

# Quick mode for checking that the code works (not for real measurements): BENCH_QUICK=1
if os.environ.get("BENCH_QUICK"):
    PARAMS.update({"point_ops": 200, "insert_ops": 100, "update_ops": 50, "delete_ops": 50, "query_repeats": 1,
                   "d1_levels": [1, 4], "d1_seconds": 2, "d2_threads": 4, "d2_seconds": {"S": 3, "M": 3, "L": 3},
                   "idle_seconds": 1})

DATA_DIR = os.environ.get("BENCH_DATA_DIR", "/data")
WORK_DIR = os.environ.get("BENCH_WORK_DIR", "/work")        # in-container copy of the dataset (keeps the slow HDD out of timings)
RESULTS_DIR = os.environ.get("BENCH_RESULTS_DIR", "/results")
DBDATA_DIR = os.environ.get("BENCH_DBDATA_DIR", "/dbdata")  # files for the embedded DBs
