"""DB adapters for round 2 - each DB uses the same interface (see base.py)."""

DB_NAMES = ["clickhouse", "opensearch", "greptimedb", "openobserve"]


def make_adapter(name, size, workdir, queries, meta):
    if name == "clickhouse":
        from .clickhouse_ import ClickHouseAdapter as A
    elif name == "opensearch":
        from .opensearch_ import OpenSearchAdapter as A
    elif name == "greptimedb":
        from .greptimedb_ import GreptimeDBAdapter as A
    elif name == "openobserve":
        from .openobserve_ import OpenObserveAdapter as A
    else:
        raise SystemExit(f"Unknown db: {name}. Choose one of: {', '.join(DB_NAMES)}")
    return A(size, workdir, queries, meta)
