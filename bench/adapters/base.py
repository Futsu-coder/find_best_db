"""Shared interface for every DB in round 2 (telemetry).

Every DB gets the same flat rows (see bench/prepare.py) and answers the same questions.
All network calls use `requests`; one Session per thread (thread-local), so the parallel rounds (T1, T2) work.

Times are Unix nanoseconds everywhere (ts, end_ts, duration). One minute = 60_000_000_000 ns.
"""
import gzip
import threading
import time

import requests

MIN = 60_000_000_000


class Adapter:
    name = "base"
    supports = set()                 # rounds it enters
    partial = set()                  # rounds it enters, but with a workaround (the plan's ⚠️)
    notes = {}                       # extra note per round
    index_notes = ""                 # schema / indexes (for the report)
    durability = ""                  # write settings (for the report)
    base_url = ""

    def __init__(self, size, workdir, queries, meta):
        self.size = size
        self.workdir = workdir
        self.q = queries
        self.meta = meta
        self._tls = threading.local()

    # ---------- HTTP helpers ----------
    @property
    def http(self):
        s = getattr(self._tls, "s", None)
        if s is None:
            s = self._tls.s = requests.Session()
            s.headers.update(self.default_headers())
        return s

    def default_headers(self):
        return {}

    def check(self, r):
        if r.status_code >= 300:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:500]}")
        return r

    # ---------- files ----------
    def path(self, rel):
        import os
        return os.path.join(self.workdir, rel)

    def read_gz(self, rel):
        with open(self.path(rel), "rb") as f:
            return f.read()

    def read_lines(self, rel):
        """Rows of one data file as a list of JSON lines (bytes, without the newline)."""
        with gzip.open(self.path(rel), "rb") as f:
            return [ln for ln in f.read().split(b"\n") if ln]

    # ---------- lifecycle ----------
    def wait_ready(self, timeout=600):
        deadline = time.time() + timeout
        last = None
        while time.time() < deadline:
            try:
                self.ping()
                return
            except Exception as e:  # noqa: BLE001
                last = e
                time.sleep(0.05)
        raise TimeoutError(f"{self.name} not ready after {timeout}s: {last!r}")

    def ping(self):
        """A simple query that succeeds only when the DB can answer (T12 stops here)."""
        raise NotImplementedError

    def setup(self):
        """Create tables / indexes / pipelines (empty DB)."""

    def server_version(self):
        return None

    def close(self):
        pass

    # ---------- ingest ----------
    def ingest_file(self, kind, rel):
        """Send one data file (one bulk request or a few). Returns rows sent. Must be thread-safe."""
        raise NotImplementedError

    def begin_ingest(self):
        """Before T1 (e.g. turn off refresh)."""

    def finish_ingest(self):
        """After T1: make every row searchable (refresh / flush). Timed as part of T1."""

    def count(self, kind):
        raise NotImplementedError

    def prepare_storage(self):
        """Before T10 (du): flush what is in memory to disk. Not timed."""

    def storage_detail(self):
        """Optional: data size as reported by the DB itself, {kind: bytes} (du of the volume is the main number)."""
        return None

    # ---------- questions (return values are compared with queries.json) ----------
    def t3(self, p):
        """Newest 100 logs of one service in a time window -> list of ts, newest first."""
        raise NotImplementedError

    def t4(self, term):
        """Number of logs whose body contains the word (case-insensitive)."""
        raise NotImplementedError

    def t5(self, p):
        """Error logs (severity_number >= 17) per minute of one system -> [[minute_ts, count], ...] by minute."""
        raise NotImplementedError

    def t6(self, trace_id):
        """Open a trace: fetch its spans -> number of spans."""
        raise NotImplementedError

    def t7(self, p):
        """Slowest 100 spans of a service in a window, above min_duration -> list of duration, slowest first."""
        raise NotImplementedError

    def t8(self, p):
        """Average per minute of one metric series -> [[minute_ts, avg], ...] by minute."""
        raise NotImplementedError

    def t9(self, p):
        """avg and max of every series of one system in a window -> [[service, metric, avg, max], ...] sorted."""
        raise NotImplementedError

    def before_delete(self):
        """Before T13, untimed (e.g. wait until rows written in T2 are on disk)."""

    def delete_before(self, cutoffs):
        """T13: delete rows with ts < cutoffs[kind] for each kind. Returns when the DB says it is done."""
        raise NotImplementedError


def minute(ts):
    return ts // MIN * MIN
