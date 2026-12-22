"""Runs every round for one DB and writes the results to results/<run_id>/.

Files talk to the PowerShell script (run\_common.ps1) through files in the run folder:
  bench_ready    bench -> PS : the bench is ready, PS can start the DB container
  started_at     PS -> bench : the DB start command has been sent (E3 is timed from here)
  phase.txt      bench -> PS : current round (PS tags its docker stats samples with it, for E2)
  du_request     bench -> PS : asks PS to measure the size of the DB volume (E1, server DBs)
  du_result.json PS -> bench : the measured size
"""
import json
import os
import platform
import random
import shutil
import statistics
import threading
import time
import traceback
from datetime import datetime, timezone
from importlib import metadata

from . import config
from .adapters import make_adapter
from .timing import latency_stats, time_ops, time_query


class Run:
    def __init__(self, db, size, run_id, rounds=None):
        self.db = db
        self.size = size
        self.run_id = run_id
        self.dir = os.path.join(config.RESULTS_DIR, run_id)
        os.makedirs(self.dir, exist_ok=True)
        self.rounds = rounds or config.ROUND_ORDER
        self.results = {"meta": {}, "rounds": {}}
        self._log = open(os.path.join(self.dir, "progress.log"), "a", encoding="utf-8")

    # ---------- helpers ----------
    def log(self, msg):
        line = f"{datetime.now().strftime('%H:%M:%S')} {msg}"
        print(line, flush=True)
        self._log.write(line + "\n")
        self._log.flush()

    def phase(self, name):
        with open(os.path.join(self.dir, "phase.txt"), "w") as f:
            f.write(name)

    def save(self):
        tmp = os.path.join(self.dir, "results.json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.results, f, indent=2, ensure_ascii=False, default=str)
        os.replace(tmp, os.path.join(self.dir, "results.json"))

    def wait_file(self, name, timeout):
        p = os.path.join(self.dir, name)
        deadline = time.time() + timeout
        while not os.path.exists(p):
            if time.time() > deadline:
                raise TimeoutError(f"waited for {name} longer than {timeout}s")
            time.sleep(0.02)
        return p

    def record(self, rid, status, summary=None, details=None, note=None):
        r = {"name": config.ROUND_NAMES.get(rid, rid), "status": status}
        if self.adapter and rid in self.adapter.partial and status == "ok":
            r["partial"] = True
        n = note or (self.adapter.notes.get(rid) if self.adapter else None)
        if n:
            r["note"] = n
        if summary is not None:
            r["summary"] = summary
        if details is not None:
            r["details"] = details
        self.results["rounds"][rid] = r
        self.save()

    # ---------- main ----------
    def execute(self):
        self.adapter = None
        meta = self.results["meta"]
        meta.update({"db": self.db, "size": self.size, "run_id": self.run_id,
                     "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     "python": platform.python_version(), "host": os.environ.get("HOST_INFO", ""),
                     "limits": os.environ.get("BENCH_LIMITS", "4 CPU / 6 GB per container"),
                     "quick": bool(os.environ.get("BENCH_QUICK"))})
        meta["packages"] = _package_versions()

        # Copy the dataset into the container first (untimed) so the slow HDD does not affect results
        src = os.path.join(config.DATA_DIR, self.size)
        work = os.path.join(config.WORK_DIR, self.size)
        if not os.path.exists(os.path.join(src, "queries.json")):
            raise SystemExit(f"Dataset {self.size} not found at {src} - run run\\generate_data.ps1 first")
        if os.path.abspath(src) != os.path.abspath(work):
            shutil.rmtree(work, ignore_errors=True)
            shutil.copytree(src, work)
        with open(os.path.join(work, "queries.json"), encoding="utf-8") as f:
            q = json.load(f)
        with open(os.path.join(work, "meta.json"), encoding="utf-8") as f:
            meta["dataset"] = json.load(f)
        self.q = q

        a = self.adapter = make_adapter(self.db, self.size, work, q)
        meta.update({"embedded": a.embedded, "durability": a.durability, "indexes": a.index_notes})
        self.save()

        # Handshake with PowerShell -> start the DB -> time E3
        self.phase("waiting")
        open(os.path.join(self.dir, "bench_ready"), "w").close()
        self.log(f"[{self.db}/{self.size}] waiting for the DB start signal ...")
        self.wait_file("started_at", 900)
        t0 = time.perf_counter()
        self.phase("E3")
        if not a.embedded:
            a.wait_ready()
            e3 = time.perf_counter() - t0
            a.setup()
            meta["server_version"] = a.server_version()
            if "E3" in self.rounds:
                self.record("E3", "ok", {"seconds": round(e3, 3)},
                            note="Time from container start until the first query succeeds (empty DB, includes Docker overhead)")
                self.log(f"E3 cold start: {e3:.2f}s")
        else:
            a.setup()
            meta["server_version"] = a.server_version()
        self.save()

        self.phase("idle")
        self.log(f"idle {config.PARAMS['idle_seconds']}s (for E2 idle memory)")
        time.sleep(config.PARAMS["idle_seconds"])

        for rid in self.rounds:
            if rid == "E3" and not a.embedded:
                continue
            if rid == "E3" and a.embedded and "A1" in self.rounds and "A1" not in self.results["rounds"]:
                continue  # embedded: E3 is measured after the data is loaded (see below)
            self.run_round(rid)
            if rid == "E1" and a.embedded and "E3" in self.rounds:
                self.run_round("E3")

        self.phase("done")
        meta["finished"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.save()
        a.close()
        self.log("finished")

    def run_round(self, rid):
        a = self.adapter
        if rid not in a.supports:
            self.record(rid, "unsupported")
            self.log(f"{rid} {config.ROUND_NAMES[rid]}: skipped (not supported)")
            return
        a1 = self.results["rounds"].get("A1")
        if rid != "A1" and a1 is not None and a1["status"] != "ok":
            # Without the data every later round would run on empty tables and give misleading numbers
            self.record(rid, "skipped", note="skipped because A1 (data load) failed")
            self.log(f"{rid} {config.ROUND_NAMES[rid]}: skipped (A1 failed)")
            return
        self.phase(rid)
        self.log(f"{rid} {config.ROUND_NAMES[rid]} ...")
        t = time.perf_counter()
        try:
            getattr(self, f"r_{rid}")()
            self.log(f"{rid} done in {time.perf_counter() - t:.1f}s")
        except Exception as e:  # noqa: BLE001
            self.record(rid, "error", note=f"{e!r}"[:500])
            self.log(f"{rid} ERROR: {e!r}")
            traceback.print_exc()

    # ---------- rounds ----------
    def r_E3(self):  # embedded only
        s = self.adapter.cold_open()
        self.record("E3", "ok", {"seconds": round(s, 3)},
                    note="Embedded: close, reopen the loaded DB file, run the first query")

    def r_A1(self):
        r = self.adapter.load()
        total = r["load_s"] + r["index_s"]
        self.record("A1", "ok", {"rows": r["rows"], "load_s": round(r["load_s"], 2),
                                 "index_s": round(r["index_s"], 2), "total_s": round(total, 2),
                                 "rows_per_sec": round(r["rows"] / r["load_s"]) if r["load_s"] else None},
                    details=r.get("details"))

    def r_E1(self):
        a = self.adapter
        a.prepare_storage()
        if a.embedded:
            b = a.storage_bytes()
        else:
            res_p = os.path.join(self.dir, "du_result.json")
            if os.path.exists(res_p):
                os.remove(res_p)
            open(os.path.join(self.dir, "du_request"), "w").close()
            self.wait_file("du_result.json", 300)
            time.sleep(0.2)
            with open(res_p, encoding="utf-8") as f:
                b = json.load(f)["bytes"]
        if b is None:
            raise RuntimeError("could not measure the disk size (du failed)")
        self.record("E1", "ok", {"bytes": b, "mb": round(b / 1024 / 1024, 1)})

    def r_B1(self):
        a = self.adapter
        h = a.new_handle()
        ids = self.q[a.point_key]
        a.point(h, ids[0])  # warm up the connection
        s = time_ops(lambda i: a.point(h, i), ids, config.PARAMS["op_time_budget_s"])
        a.close_handle(h)
        self.record("B1", "ok", s)

    def _query_round(self, rid, items, fn, label):
        a = self.adapter
        h = a.new_handle()
        rep = config.PARAMS["query_repeats"]
        det = {}
        for key, item in items:
            det[key] = time_query(lambda: fn(h, item), rep)
        a.close_handle(h)
        meds = [d["median_ms"] for d in det.values()]
        summary = {"queries": len(det), "total_median_ms": round(sum(meds), 3),
                   "median_of_medians_ms": round(statistics.median(meds), 3)}
        return summary, det

    def r_B2(self):
        items = [(f"b2_{i}", p) for i, p in enumerate(self.q["b2"])]
        s, d = self._query_round("B2", items, self.adapter.b2, "b2")
        self.record("B2", "ok", s, d)

    def r_B3(self):
        items = [(n, n) for n in self.adapter.b3_names]
        s, d = self._query_round("B3", items, self.adapter.b3, "b3")
        self.record("B3", "ok", s, d)

    def r_B4(self):
        items = [(n, n) for n in self.adapter.b4_names]
        s, d = self._query_round("B4", items, self.adapter.b4, "b4")
        self.record("B4", "ok", s, d)

    def r_C1(self):
        items = [(t, t) for t in self.q["fts_terms"]]
        s, d = self._query_round("C1", items, self.adapter.fts, "fts")
        hits = [v["result"]["rows"] if v["result"] and "rows" in v["result"] else 0 for v in d.values()]
        s["avg_hits_top10"] = round(sum(hits) / len(hits), 2) if hits else 0
        self.record("C1", "ok", s, d)

    def r_C2(self):
        a = self.adapter
        h = a.new_handle()
        k = config.PARAMS["knn_k"]
        rep = config.PARAMS["query_repeats"]
        lat, recalls = [], []
        for v in self.q["vectors"]:
            got = a.knn(h, v["vector"], k)
            recalls.append(len(set(int(x) for x in got) & set(v["truth"])) / k)
            for _ in range(rep):
                t = time.perf_counter()
                a.knn(h, v["vector"], k)
                lat.append(time.perf_counter() - t)
        a.close_handle(h)
        s = latency_stats(lat, sum(lat))
        s["recall_at_10"] = round(sum(recalls) / len(recalls), 4)
        s["queries"] = len(self.q["vectors"])
        self.record("C2", "ok", s)

    def r_A2(self):
        a = self.adapter
        h = a.new_handle()
        base = a.insert_id_base()
        rows = [a.make_insert_row(base + 1 + i) for i in range(config.PARAMS["insert_ops"])]
        s = time_ops(lambda r: a.insert(h, r), rows, config.PARAMS["op_time_budget_s"])
        a.close_handle(h)
        self.record("A2", "ok", s)

    def r_A3(self):
        a = self.adapter
        h = a.new_handle()
        b = config.PARAMS["op_time_budget_s"]
        up = time_ops(lambda i: a.update(h, i), self.q[a.update_key], b)
        de = time_ops(lambda i: a.delete(h, i), self.q[a.delete_key], b)
        a.close_handle(h)
        summary = {"update_ops_per_sec": up["ops_per_sec"], "update_p50_ms": up["p50_ms"],
                   "delete_ops_per_sec": de["ops_per_sec"], "delete_p50_ms": de["p50_ms"],
                   "ops_per_sec": round((up["ops"] + de["ops"]) / (up["wall_s"] + de["wall_s"]), 1)
                   if (up["wall_s"] + de["wall_s"]) > 0 else None}
        self.record("A3", "ok", summary, {"update": up, "delete": de})

    def _concurrent(self, threads, seconds, op_factory):
        """Runs op_factory(tid, handle, rng) -> fn() across several threads until time runs out."""
        a = self.adapter
        lat_all, err_all = [], [0]
        lock = threading.Lock()
        barrier = threading.Barrier(threads + 1)
        stop = [0.0]

        def worker(tid):
            h = a.new_handle()
            rng = random.Random(config.SEED + tid)
            fn = op_factory(tid, h, rng)
            lat, err = [], 0
            barrier.wait()
            while time.perf_counter() < stop[0]:
                t = time.perf_counter()
                try:
                    fn()
                    lat.append(time.perf_counter() - t)
                except Exception:  # noqa: BLE001
                    err += 1
            a.close_handle(h)
            with lock:
                lat_all.extend(lat)
                err_all[0] += err

        ts = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(threads)]
        for t in ts:
            t.start()
        stop[0] = time.perf_counter() + 3600  # temporary value until every thread is ready
        barrier.wait()
        start = time.perf_counter()
        stop[0] = start + seconds
        for t in ts:
            t.join()
        wall = time.perf_counter() - start
        s = latency_stats(lat_all, wall)
        s["threads"] = threads
        s["errors"] = err_all[0]
        return s

    def r_D1(self):
        a = self.adapter
        ids = self.q[a.point_key]

        def factory(tid, h, rng):
            return lambda: a.point(h, ids[rng.randrange(len(ids))])

        det = {}
        for n in config.PARAMS["d1_levels"]:
            self.log(f"  D1 {n} threads")
            det[f"threads_{n}"] = self._concurrent(n, config.PARAMS["d1_seconds"], factory)
        top = det[f"threads_{max(config.PARAMS['d1_levels'])}"]
        best = max(det.values(), key=lambda x: x["ops_per_sec"] or 0)
        self.record("D1", "ok", {"ops_per_sec_max_threads": top["ops_per_sec"], "p95_ms_max_threads": top["p95_ms"],
                                 "best_ops_per_sec": best["ops_per_sec"], "best_threads": best["threads"],
                                 "errors": sum(d["errors"] for d in det.values())}, det,
                    note="Point lookups from many threads at once (Python threads; the client may be a bottleneck)")

    def r_D2(self):
        a = self.adapter
        ids = self.q[a.point_key]
        base = a.insert_id_base() + 20_000_000

        def factory(tid, h, rng):
            counter = [0]

            def op():
                if rng.random() < 0.8:
                    a.point(h, ids[rng.randrange(len(ids))])
                else:
                    counter[0] += 1
                    a.insert(h, a.make_insert_row(base + tid * 1_000_000 + counter[0]))
            return op

        secs = config.PARAMS["d2_seconds"][self.size]
        s = self._concurrent(config.PARAMS["d2_threads"], secs, factory)
        s["seconds"] = secs
        self.record("D2", "ok", s)


def _package_versions():
    out = {}
    for p in ["duckdb", "sqlite-vec", "psycopg", "clickhouse-connect", "opensearch-py", "qdrant-client",
              "valkey", "pyarrow", "fastembed", "requests"]:
        try:
            out[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            pass
    import sqlite3
    out["sqlite_library"] = sqlite3.sqlite_version
    return out
