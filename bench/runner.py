"""Runs every round (T1-T13) for one DB and writes the results to results/<run_id>/.

Files talk to the PowerShell script (run\\_common.ps1) through files in the run folder:
  bench_ready    bench -> PS : the bench is ready, PS can start the DB container
  started_at     PS -> bench : the DB start command has been sent (T12 is timed from here)
  phase.txt      bench -> PS : current round (PS tags its docker stats samples with it, for T11)
  du_request     bench -> PS : asks PS to measure the size of the DB volume (T10)
  du_result.json PS -> bench : the measured size
"""
import json
import math
import os
import platform
import shutil
import statistics
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from importlib import metadata

from . import config
from .adapters import make_adapter
from .timing import latency_stats, pct, time_ops

KINDS = config.KINDS


# ------------------------------------------------------------------ answer check
def same(got, want):
    """True if a DB result matches the right answer from queries.json.
    Integers (ts, counts, durations) must match exactly (a DB may send them back as float: allow float rounding);
    floats (averages) may differ by 1e-6 relative (different summing order)."""
    if isinstance(want, (list, tuple)):
        if not isinstance(got, (list, tuple)) or len(got) != len(want):
            return False
        return all(same(g, w) for g, w in zip(got, want))
    if want is None or got is None:
        return want is None and got is None
    if isinstance(want, bool) or isinstance(want, str):
        return str(got) == str(want)
    try:
        g = float(got)
    except (TypeError, ValueError):
        return False
    if isinstance(want, int):
        if isinstance(got, int):
            return got == want
        return abs(g - want) <= max(1.0, abs(want) * 2 ** -52 * 4)
    return math.isclose(g, float(want), rel_tol=1e-6, abs_tol=1e-9)


def _short(v, n=200):
    return json.dumps(v, default=str)[:n]


class Run:
    def __init__(self, db, size, run_id, rounds=None):
        self.db = db
        self.size = size
        self.run_id = run_id
        self.dir = os.path.join(config.RESULTS_DIR, run_id)
        os.makedirs(self.dir, exist_ok=True)
        self.rounds = rounds or config.ROUND_ORDER
        self.results = {"meta": {}, "rounds": {}}
        self.adapter = None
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

    def ok(self, rid):
        r = self.results["rounds"].get(rid)
        return bool(r) and r["status"] == "ok"

    # ---------- main ----------
    def execute(self):
        meta = self.results["meta"]
        meta.update({"db": self.db, "size": self.size, "run_id": self.run_id, "round": 2,
                     "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     "python": platform.python_version(), "host": os.environ.get("HOST_INFO", ""),
                     "limits": os.environ.get("BENCH_LIMITS", "4 CPU / 6 GB per container"),
                     "quick": bool(os.environ.get("BENCH_QUICK")), "params": config.PARAMS})
        meta["packages"] = _package_versions()

        # Copy the dataset into the container first (untimed) so the slow HDD does not affect results
        src = os.path.join(config.TELEMETRY_DIR, self.size)
        work = os.path.join(config.WORK_DIR, self.size)
        if not os.path.exists(os.path.join(src, "queries.json")):
            raise SystemExit(f"Dataset {self.size} not found at {src} - run run\\prepare_data.ps1 -Size {self.size} first")
        if os.path.abspath(src) != os.path.abspath(work):
            shutil.rmtree(work, ignore_errors=True)
            shutil.copytree(src, work)
        with open(os.path.join(work, "queries.json"), encoding="utf-8") as f:
            self.q = json.load(f)
        with open(os.path.join(work, "meta.json"), encoding="utf-8") as f:
            self.ds = meta["dataset"] = json.load(f)

        a = self.adapter = make_adapter(self.db, self.size, work, self.q, self.ds)
        meta.update({"durability": a.durability, "indexes": a.index_notes})
        self.save()

        # Handshake with PowerShell -> start the DB -> time T12
        self.phase("waiting")
        open(os.path.join(self.dir, "bench_ready"), "w").close()
        self.log(f"[{self.db}/{self.size}] waiting for the DB start signal ...")
        self.wait_file("started_at", 900)
        t0 = time.perf_counter()
        self.phase("T12")
        a.wait_ready()
        t12 = time.perf_counter() - t0
        meta["server_version"] = a.server_version()
        if "T12" in self.rounds:
            self.record("T12", "ok", {"seconds": round(t12, 3)},
                        note="Time from container start until the first query succeeds (empty DB, includes Docker overhead)")
            self.log(f"T12 cold start: {t12:.2f}s")
        a.setup()
        self.save()

        self.phase("idle")
        self.log(f"idle {config.PARAMS['idle_seconds']}s (for T11 idle memory)")
        time.sleep(config.PARAMS["idle_seconds"])

        for rid in self.rounds:
            if rid in ("T12", "T11"):
                continue
            self.run_round(rid)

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
        t1 = self.results["rounds"].get("T1")
        if rid != "T1" and t1 is not None and t1["status"] != "ok":
            # Without the data every later round would run on empty tables and give misleading numbers
            self.record(rid, "skipped", note="skipped because T1 (bulk ingest) failed")
            self.log(f"{rid} {config.ROUND_NAMES[rid]}: skipped (T1 failed)")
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

    # ---------- shared pieces ----------
    def _ingest(self, kind, files):
        """Send files with N parallel workers. Returns (rows, seconds). Raises on the first failed file."""
        a = self.adapter
        t = time.perf_counter()
        with ThreadPoolExecutor(config.PARAMS["ingest_workers"]) as ex:
            for _ in ex.map(lambda f: a.ingest_file(kind, f["file"]), files):
                pass
        return sum(f["rows"] for f in files), time.perf_counter() - t

    def _wait_counts(self, want, timeout):
        """Poll count(kind) until it equals want[kind] (some DBs make rows visible a little later)."""
        a = self.adapter
        deadline = time.time() + timeout
        got = {}
        while True:
            got = {k: a.count(k) for k in want}
            if got == want or time.time() > deadline:
                return got
            time.sleep(1)

    def _questions(self, items, fn):
        """items = [(key, param, answer)]. First run (cold) + repeats (warm); checks the first result."""
        rep = config.PARAMS["query_repeats"]
        det = {}
        for key, p, want in items:
            t = time.perf_counter()
            got = fn(p)
            first = time.perf_counter() - t
            warm = []
            for _ in range(rep):
                t = time.perf_counter()
                fn(p)
                warm.append(time.perf_counter() - t)
            wm = [x * 1000 for x in warm] or [first * 1000]
            d = {"first_ms": round(first * 1000, 3), "median_ms": round(statistics.median(wm), 3),
                 "p95_ms": round(pct(wm, 95), 3), "correct": same(got, want)}
            if not d["correct"]:
                d["got"] = _short(got)
                d["want"] = _short(want)
            det[key] = d
        meds = [d["median_ms"] for d in det.values()]
        n_ok = sum(d["correct"] for d in det.values())
        summary = {"queries": len(det), "correct": n_ok, "all_correct": n_ok == len(det),
                   "total_median_ms": round(sum(meds), 3), "median_of_medians_ms": round(statistics.median(meds), 3)}
        return summary, det

    # ---------- rounds ----------
    def r_T1(self):
        a = self.adapter
        a.begin_ingest()
        det, rows_all, secs_all = {}, 0, 0.0
        for kind in KINDS:
            files = self.ds["files"][kind]
            if not files:
                continue
            self.log(f"  T1 {kind}: {len(files)} file(s), {sum(f['rows'] for f in files):,} rows")
            rows, secs = self._ingest(kind, files)
            det[kind] = {"rows": rows, "seconds": round(secs, 2), "rows_per_sec": round(rows / secs) if secs else None}
            rows_all += rows
            secs_all += secs
        t = time.perf_counter()
        a.finish_ingest()
        fin = time.perf_counter() - t
        total = secs_all + fin
        want = {k: self.ds["counts"][k] for k in KINDS}
        got = self._wait_counts(want, 120)
        summary = {"rows": rows_all, "ingest_s": round(secs_all, 2), "finish_s": round(fin, 2), "total_s": round(total, 2),
                   "rows_per_sec": round(rows_all / total) if total else None, "counts_ok": got == want}
        for k, d in det.items():
            summary[f"{k}_rows_per_sec"] = d["rows_per_sec"]
        det["counts"] = {"want": want, "got": got}
        note = None if got == want else f"row count after ingest does not match: got {got}, want {want}"
        self.record("T1", "ok", summary, det, note=note)

    def r_T10(self):
        a = self.adapter
        a.prepare_storage()
        res_p = os.path.join(self.dir, "du_result.json")
        if os.path.exists(res_p):
            os.remove(res_p)
        open(os.path.join(self.dir, "du_request"), "w").close()
        self.wait_file("du_result.json", 300)
        time.sleep(0.2)
        with open(res_p, encoding="utf-8") as f:
            b = json.load(f)["bytes"]
        if not b:
            raise RuntimeError("could not measure the disk size (du failed)")
        raw = sum(self.ds["raw_bytes"].values())
        detail = None
        try:
            detail = a.storage_detail()
        except Exception as e:  # noqa: BLE001
            detail = {"error": repr(e)[:200]}
        self.record("T10", "ok", {"bytes": b, "mb": round(b / 1024 / 1024, 1), "raw_json_mb": round(raw / 1024 / 1024, 1),
                                  "compression_ratio": round(raw / b, 2)},
                    {"raw_bytes": self.ds["raw_bytes"], "db_reported": detail},
                    note="disk blocks used by the DB volume after T1 (du -sk); ratio = raw JSON size / size on disk")

    def r_T3(self):
        items = [(f"t3_{i}", p, p["answer"]) for i, p in enumerate(self.q["t3"])]
        s, d = self._questions(items, self.adapter.t3)
        self.record("T3", "ok", s, d)

    def r_T4(self):
        a = self.adapter
        items = [(it["term"], it["term"], it["answer"]) for it in self.q["t4"]]
        s, d = self._questions(items, a.t4)
        # Every DB splits words a little differently, so T4 reports how many it found against the answer
        acc = []
        for (term, _, want) in items:
            r = d[term]
            got = want if r["correct"] else json.loads(r["got"])
            r["found"] = got
            r["answer"] = want
            acc.append(1.0 if want == 0 and got == 0 else (min(got, want) / max(got, want) if max(got, want) else 0))
        s["accuracy"] = round(sum(acc) / len(acc), 4) if acc else None
        self.record("T4", "ok", s, d)

    def r_T5(self):
        items = [(p["system"], p, p["answer"]) for p in self.q["t5"]]
        s, d = self._questions(items, self.adapter.t5)
        self.record("T5", "ok", s, d)

    def r_T6(self):
        a = self.adapter
        traces = self.q["t6"][:config.PARAMS["trace_ops"]]
        bad = []

        def op(t):
            n = a.t6(t["trace_id"])
            if n != t["answer"] and len(bad) < 5:
                bad.append({"trace_id": t["trace_id"], "got": n, "want": t["answer"]})
            elif n != t["answer"]:
                bad.append(None)

        a.t6(traces[0]["trace_id"])  # warm up the connection
        s = time_ops(op, traces, config.PARAMS["op_time_budget_s"])
        s["correct"] = s["ops"] - s["errors"] - len(bad)
        s["all_correct"] = s["correct"] == s["ops"]
        self.record("T6", "ok", s, {"wrong": [b for b in bad if b]} if bad else None)

    def r_T7(self):
        items = [(f"t7_{i}", p, p["answer"]) for i, p in enumerate(self.q["t7"])]
        s, d = self._questions(items, self.adapter.t7)
        self.record("T7", "ok", s, d)

    def r_T8(self):
        items = [(f"t8_{i}", p, p["answer"]) for i, p in enumerate(self.q["t8"])]
        s, d = self._questions(items, self.adapter.t8)
        self.record("T8", "ok", s, d)

    def r_T9(self):
        items = [(f"t9_{i}", p, p["answer"]) for i, p in enumerate(self.q["t9"])]
        s, d = self._questions(items, self.adapter.t9)
        self.record("T9", "ok", s, d)

    def r_T2(self):
        """Re-ingest the oldest log files while T3 questions run from other threads."""
        a = self.adapter
        files = [f for f in self.ds["files"]["logs"] if f["file"] in set(self.q["t2"]["files"])]
        qs = self.q["t3"]
        lat, errors, stop = [], [0], threading.Event()
        lock = threading.Lock()

        def query_loop(tid):
            i = tid
            while not stop.is_set():
                t = time.perf_counter()
                try:
                    a.t3(qs[i % len(qs)])
                    with lock:
                        lat.append(time.perf_counter() - t)
                except Exception:  # noqa: BLE001
                    with lock:
                        errors[0] += 1
                i += 1

        threads = [threading.Thread(target=query_loop, args=(i,), daemon=True)
                   for i in range(config.PARAMS["t2_query_threads"])]
        for th in threads:
            th.start()
        try:
            rows, secs = self._ingest("logs", files)
        finally:
            stop.set()
            for th in threads:
                th.join()
        t = time.perf_counter()
        a.finish_ingest()
        fin = time.perf_counter() - t
        want = self.ds["counts"]["logs"] + rows
        got = self._wait_counts({"logs": want}, 120)["logs"]
        ls = latency_stats(lat, secs)
        summary = {"rows": rows, "ingest_s": round(secs, 2), "finish_s": round(fin, 2),
                   "ingest_rows_per_sec": round(rows / secs) if secs else None,
                   "queries": ls["ops"], "query_p50_ms": ls["p50_ms"], "query_p95_ms": ls["p95_ms"],
                   "query_errors": errors[0], "counts_ok": got == want}
        t3 = self.results["rounds"].get("T3")
        if t3 and t3["status"] == "ok":
            summary["t3_alone_median_ms"] = t3["summary"]["median_of_medians_ms"]
        note = None if got == want else f"logs count after T2 does not match: got {got}, want {want}"
        self.record("T2", "ok", summary, {"query_latency": ls}, note=note)

    def r_T13(self):
        a = self.adapter
        t13 = self.q["t13"]
        want = dict(t13["answer"])
        if not self.ok("T2"):  # T2 adds log rows; without it, those rows are not in the DB
            want["logs"] -= t13.get("t2_logs_kept", 0)
        a.before_delete()
        before = {k: a.count(k) for k in KINDS}
        t = time.perf_counter()
        a.delete_before(t13["cutoff"])
        cmd_s = time.perf_counter() - t
        got = self._wait_counts(want, config.PARAMS["retention_timeout_s"])
        total = time.perf_counter() - t
        ok = got == want
        summary = {"seconds": round(total, 3), "command_s": round(cmd_s, 3), "all_correct": ok,
                   "deleted_rows": sum(before.values()) - sum(got.values())}
        note = None
        if not ok:
            note = f"rows left do not match after {config.PARAMS['retention_timeout_s']}s: got {got}, want {want}"
        self.record("T13", "ok", summary, {"before": before, "after": got, "want": want, "cutoff": t13["cutoff"]}, note=note)


def _package_versions():
    out = {}
    for p in ["duckdb", "requests"]:
        try:
            out[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            pass
    return out
