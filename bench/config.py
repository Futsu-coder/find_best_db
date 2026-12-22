"""Shared settings for round 2 (telemetry): dataset sizes, round parameters, paths."""
import os

SEED = 42

# Rows per kind for each size (roadmap-telemetry.md section 3.5). S is a prefix of M, M of L (by time).
SIZES = {
    "S": {"logs": 100_000, "spans": 100_000, "metrics": 1_000_000},
    "M": {"logs": 1_000_000, "spans": 1_000_000, "metrics": 10_000_000},
    "L": {"logs": 10_000_000, "spans": 10_000_000, "metrics": 100_000_000},
}
KINDS = ["logs", "spans", "metrics"]
CHUNK_ROWS = 200_000          # rows per data file (one bulk request = one file, sent by parallel workers)

# Order of the rounds inside one DB run (all DBs use the same order).
# Reads run before writes (T2 adds rows, T13 deletes rows) so every DB reads exactly the same data.
# T11 (peak memory) is not a step of its own: it is computed afterwards from the docker stats samples.
ROUND_ORDER = ["T12", "T1", "T10", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T2", "T13"]

ROUND_NAMES = {
    "T1": "Bulk Ingest",
    "T2": "Ingest + Search together",
    "T3": "Log filter (service + time)",
    "T4": "Log full-text search",
    "T5": "Errors per minute",
    "T6": "Trace by ID",
    "T7": "Slow spans of a service",
    "T8": "Metric graph (avg per minute)",
    "T9": "Metric overview (many series)",
    "T10": "Storage (compression)",
    "T11": "Peak memory",
    "T12": "Cold start",
    "T13": "Retention delete",
}

PARAMS = {
    "ingest_workers": 4,        # T1/T2: parallel bulk requests (each sends one data file)
    "query_repeats": 5,         # T3-T9: warm repeats after the first run
    "trace_ops": 200,           # T6: trace IDs to open, one at a time
    "op_time_budget_s": 120,    # stop a per-op round early once this much time has passed
    "t2_query_threads": 2,      # T2: threads running T3 queries while data is being ingested
    "t2_fraction": 0.2,         # T2: re-ingest the oldest 20% of the logs (prepare.py counts the ones newer than the logs T13 cutoff)
    "idle_seconds": 10,         # wait before T1 so T11 can sample idle memory
    "retention_timeout_s": 900, # T13: async deletes (OpenObserve) - wait at most this long
}

# Quick mode for checking that the code works (not for real measurements): BENCH_QUICK=1
if os.environ.get("BENCH_QUICK"):
    PARAMS.update({"query_repeats": 1, "trace_ops": 20, "idle_seconds": 1, "retention_timeout_s": 120})

DATA_DIR = os.environ.get("BENCH_DATA_DIR", "/data")
TELEMETRY_DIR = os.path.join(DATA_DIR, "telemetry")
CONVERTED_DIR = os.path.join(TELEMETRY_DIR, "converted")     # output of tools/telemetry/convert_rcaeval.py
PREP_DB = os.environ.get("BENCH_PREP_DB", os.path.join(TELEMETRY_DIR, "prepare.duckdb"))  # sorted copy kept between sizes
WORK_DIR = os.environ.get("BENCH_WORK_DIR", "/work")         # in-container copy of the dataset (keeps the slow HDD out of timings)
RESULTS_DIR = os.environ.get("BENCH_RESULTS_DIR", "/results")
