"""DB adapters - each DB uses the same interface (see base.py)."""

DB_NAMES = ["sqlite", "duckdb", "postgres", "supabase_rest", "clickhouse", "opensearch", "qdrant", "valkey"]


def make_adapter(name, size, workdir, queries):
    if name == "sqlite":
        from .sqlite_ import SQLiteAdapter as A
    elif name == "duckdb":
        from .duckdb_ import DuckDBAdapter as A
    elif name == "postgres":
        from .postgres_ import PostgresAdapter as A
    elif name == "supabase_rest":
        from .supabase_rest import SupabaseRestAdapter as A
    elif name == "clickhouse":
        from .clickhouse_ import ClickHouseAdapter as A
    elif name == "opensearch":
        from .opensearch_ import OpenSearchAdapter as A
    elif name == "qdrant":
        from .qdrant_ import QdrantAdapter as A
    elif name == "valkey":
        from .valkey_ import ValkeyAdapter as A
    else:
        raise SystemExit(f"Unknown db: {name}. Choose one of: {', '.join(DB_NAMES)}")
    return A(size, workdir, queries)
