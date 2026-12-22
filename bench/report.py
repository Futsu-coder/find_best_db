"""Builds the result files.

summarize -> results/<run_id>/summary.md  (short, for reading later) + adds E2 to results.json
compare   -> results/scoreboard_<size>.md (ranks every DB per round, using each DB's latest run)
"""
import glob
import json
import os
import re
import statistics
from collections import defaultdict

from . import config

# Main metric of each round: (key in summary, direction, unit)
METRICS = {
    "A1": ("rows_per_sec", "higher", "rows/s"),
    "A2": ("ops_per_sec", "higher", "ops/s"),
    "A3": ("ops_per_sec", "higher", "ops/s"),
    "B1": ("p50_ms", "lower", "ms p50"),
    "B2": ("total_median_ms", "lower", "ms total"),
    "B3": ("total_median_ms", "lower", "ms total"),
    "B4": ("total_median_ms", "lower", "ms total"),
    "C1": ("median_of_medians_ms", "lower", "ms median"),
    "C2": ("p50_ms", "lower", "ms p50"),
    "D1": ("best_ops_per_sec", "higher", "ops/s"),
    "D2": ("ops_per_sec", "higher", "ops/s"),
    "E1": ("mb", "lower", "MB"),
    "E2": ("peak_total_mb", "lower", "MB peak"),
    "E3": ("seconds", "lower", "s"),
}
ALL_ROUNDS = ["A1", "A2", "A3", "B1", "B2", "B3", "B4", "C1", "C2", "D1", "D2", "E1", "E2", "E3"]

_UNITS = {"b": 1, "kib": 1024, "mib": 1024 ** 2, "gib": 1024 ** 3, "kb": 1000, "mb": 1000 ** 2, "gb": 1000 ** 3}


def _mem_mb(s):
    m = re.match(r"\s*([\d.]+)\s*([A-Za-z]+)", s or "")
    if not m:
        return None
    return float(m.group(1)) * _UNITS.get(m.group(2).lower(), 1) / 1024 / 1024


def _load(run_dir):
    with open(os.path.join(run_dir, "results.json"), encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------ E2
def compute_e2(run_dir, db_meta):
    path = os.path.join(run_dir, "docker_stats.jsonl")
    if not os.path.exists(path):
        return None
    samples = []
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    samples.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    if not samples:
        return None
    per = defaultdict(list)  # container -> [(phase, mb, cpu)]
    totals = []
    for s in samples:
        tot = 0.0
        for st in s.get("stats", []):
            mb = _mem_mb((st.get("MemUsage") or "").split("/")[0])
            cpu = float((st.get("CPUPerc") or "0%").rstrip("%") or 0)
            if mb is None:
                continue
            role = "bench" if st.get("Name", "").startswith("dbrunner") else "db"
            per[st.get("Name")].append((s.get("phase"), mb, cpu))
            # embedded DBs: the DB lives in the bench container, so count bench; server DBs: count only DB containers
            if db_meta.get("embedded") or role == "db":
                tot += mb
        totals.append((s.get("phase"), tot))
    out = {"containers": {}}
    for name, rows in per.items():
        idle = [mb for ph, mb, _ in rows if ph == "idle"]
        peak = max(rows, key=lambda r: r[1])
        out["containers"][name] = {"idle_mb": round(statistics.median(idle), 1) if idle else None,
                                   "peak_mb": round(peak[1], 1), "peak_phase": peak[0],
                                   "peak_cpu_pct": round(max(r[2] for r in rows), 1)}
    idle_tot = [t for ph, t in totals if ph == "idle"]
    peak_tot = max(totals, key=lambda r: r[1])
    out["idle_total_mb"] = round(statistics.median(idle_tot), 1) if idle_tot else None
    out["peak_total_mb"] = round(peak_tot[1], 1)
    out["peak_phase"] = peak_tot[0]
    out["samples"] = len(samples)
    return out


# ------------------------------------------------------------------ summary.md
def _fmt(v):
    if v is None:
        return "-"
    if isinstance(v, float):
        if v < 1:
            return f"{v:.3f}"
        return f"{v:,.2f}" if v < 1000 else f"{v:,.0f}"
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


def key_result(rid, r):
    s = r.get("summary") or {}
    if rid == "A1":
        return f"{_fmt(s.get('rows_per_sec'))} rows/s (load {_fmt(s.get('load_s'))}s + index {_fmt(s.get('index_s'))}s)"
    if rid in ("A2", "B1"):
        extra = f", stopped by time budget at {s.get('ops')}/{s.get('planned')}" if s.get("stopped_by_budget") else ""
        err = f", errors {s.get('errors')}" if s.get("errors") else ""
        return f"{_fmt(s.get('ops_per_sec'))} ops/s, p50 {_fmt(s.get('p50_ms'))} ms, p99 {_fmt(s.get('p99_ms'))} ms{extra}{err}"
    if rid == "A3":
        return (f"update {_fmt(s.get('update_ops_per_sec'))} ops/s (p50 {_fmt(s.get('update_p50_ms'))} ms), "
                f"delete {_fmt(s.get('delete_ops_per_sec'))} ops/s (p50 {_fmt(s.get('delete_p50_ms'))} ms)")
    if rid in ("B2", "B3", "B4"):
        return f"total {_fmt(s.get('total_median_ms'))} ms over {s.get('queries')} queries (median per query {_fmt(s.get('median_of_medians_ms'))} ms)"
    if rid == "C1":
        return f"median {_fmt(s.get('median_of_medians_ms'))} ms/query, avg hits {s.get('avg_hits_top10')}/10"
    if rid == "C2":
        return f"p50 {_fmt(s.get('p50_ms'))} ms, p95 {_fmt(s.get('p95_ms'))} ms, recall@10 {s.get('recall_at_10')}"
    if rid == "D1":
        return (f"best {_fmt(s.get('best_ops_per_sec'))} ops/s @ {s.get('best_threads')} threads; "
                f"@max threads {_fmt(s.get('ops_per_sec_max_threads'))} ops/s, p95 {_fmt(s.get('p95_ms_max_threads'))} ms, errors {s.get('errors')}")
    if rid == "D2":
        return f"{_fmt(s.get('ops_per_sec'))} ops/s, p95 {_fmt(s.get('p95_ms'))} ms, errors {s.get('errors')} ({s.get('seconds')}s)"
    if rid == "E1":
        return f"{_fmt(s.get('mb'))} MB"
    if rid == "E2":
        return f"idle {_fmt(s.get('idle_total_mb'))} MB, peak {_fmt(s.get('peak_total_mb'))} MB (during {s.get('peak_phase')})"
    if rid == "E3":
        return f"{_fmt(s.get('seconds'))} s"
    return json.dumps(s)[:150]


def write_summary(run_dir):
    res = _load(run_dir)
    meta = res["meta"]
    e2 = compute_e2(run_dir, meta)
    a1 = res["rounds"].get("A1")
    if e2 and a1 is not None and a1["status"] != "ok":
        res["rounds"]["E2"] = {"name": "Memory Usage", "status": "skipped",
                               "note": "skipped because A1 (data load) failed"}
    elif e2:
        res["rounds"]["E2"] = {"name": "Memory Usage", "status": "ok", "summary": e2}
    if e2:
        with open(os.path.join(run_dir, "results.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)

    ds = meta.get("dataset", {})
    lines = [f"# {meta['db']} / {meta['size']} - {meta['run_id']}"
             + ("  (QUICK MODE - system test only, not real results)" if meta.get("quick") else ""), "",
             f"- version: {meta.get('server_version')}",
             f"- dataset: {ds.get('counts')} products={ds.get('products_source')}"
             + (" (FAKE embeddings)" if ds.get("fake_embeddings") else ""),
             f"- durability: {meta.get('durability')}",
             f"- limits: {meta.get('limits', '4 CPU / 6 GB per container')}",
             f"- indexes: {meta.get('indexes')}",
             f"- time: {meta.get('started')} -> {meta.get('finished', 'NOT FINISHED')}", "",
             "| round | status | result |", "|---|---|---|"]
    for rid in ALL_ROUNDS:
        r = res["rounds"].get(rid)
        if not r:
            lines.append(f"| {rid} | not run | |")
            continue
        st = r["status"] + (" ⚠️" if r.get("partial") else "")
        txt = key_result(rid, r) if r["status"] == "ok" else (r.get("note") or "")[:200].replace("\n", " ").replace("|", "/")
        if r["status"] == "ok" and r.get("note"):
            txt += f" _({r['note']})_"
        lines.append(f"| {rid} {config.ROUND_NAMES.get(rid, '')} | {st} | {txt} |")

    # Short fingerprint of each query result, to check whether every DB returns the same answer
    fp = []
    for rid in ("B2", "B3", "B4"):
        r = res["rounds"].get(rid)
        if r and r.get("details"):
            parts = [f"{k}={(v.get('result') or {}).get('hash') or (v.get('result') or {}).get('value')}"
                     for k, v in r["details"].items()]
            fp.append(f"- {rid}: " + ", ".join(parts))
    if fp:
        lines += ["", "Result check (hash should match across DBs):"] + fp
    errs = [f"- {rid}: {(r.get('note') or '')[:400]}" for rid, r in res["rounds"].items() if r["status"] == "error"]
    if errs:
        lines += ["", "Errors:"] + errs
    with open(os.path.join(run_dir, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return os.path.join(run_dir, "summary.md")


# ------------------------------------------------------------------ scoreboard
def compare(size=None):
    runs = {}
    for p in sorted(glob.glob(os.path.join(config.RESULTS_DIR, "*", "results.json"))):
        try:
            with open(p, encoding="utf-8") as f:
                r = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        m = r.get("meta", {})
        if not m.get("finished") or m.get("quick") or (size and m.get("size") != size):
            continue
        if str(m.get("run_id", "")).startswith("baseline_"):  # machine check, not a competition run
            continue
        runs.setdefault((m["size"], m["db"]), []).append(r)
    written = []
    for sz in sorted({k[0] for k in runs}):
        # Each round uses the newest run that has a result for that round (runs with -Rounds only replace those rounds)
        dbs = {}
        for (s, db), lst in runs.items():
            if s != sz:
                continue
            merged = {"rounds": {}, "runs": []}
            for r in sorted(lst, key=lambda x: (x["meta"].get("started") or "", x["meta"]["run_id"])):  # UTC time, not the id (ids can carry a Thai-calendar year)
                merged["runs"].append(r["meta"]["run_id"])
                merged["rounds"].update(r["rounds"])
            dbs[db] = merged
            merged["limits"] = {r["meta"].get("limits", "4 CPU / 6 GB per container") for r in lst}
        all_limits = sorted(set().union(*(d["limits"] for d in dbs.values())))
        lines = [f"# Scoreboard - size {sz}", "",
                 f"Resource limits: {' | '.join(all_limits)}", ""]
        if len(all_limits) > 1:
            lines += ["⚠️ The runs used different resource limits - this is not a fair comparison. Rerun the DBs so every one uses the same limit:", ""]
            lines += [f"- {db}: {' | '.join(sorted(d['limits']))}" for db, d in sorted(dbs.items())]
            lines.append("")
        lines += [
                 "Each round uses the DB's newest finished result for that round. ⚠️ = entered, but not its strength / needs an extension / different dataset.",
                 "Points: 1st place = number of entrants in that round, then down by 1. Not supported = 0.", ""]
        points = defaultdict(int)
        wins = defaultdict(list)
        for rid in ALL_ROUNDS:
            key, direction, unit = METRICS[rid]
            entries = []
            for db, r in dbs.items():
                rr = r["rounds"].get(rid)
                if rr and rr["status"] == "ok" and (rr.get("summary") or {}).get(key) is not None:
                    entries.append((db, rr["summary"][key], rr.get("partial", False)))
            entries.sort(key=lambda e: e[1], reverse=(direction == "higher"))
            lines.append(f"## {rid} {config.ROUND_NAMES[rid]} ({unit}, {'higher' if direction == 'higher' else 'lower'} is better)")
            if not entries:
                lines += ["(no results)", ""]
                continue
            lines += ["| rank | db | value | points |", "|---|---|---|---|"]
            n = len(entries)
            for i, (db, v, partial) in enumerate(entries):
                pts = n - i
                points[db] += pts
                if i == 0:
                    wins[db].append(rid)
                extra = ""
                if rid == "C2":
                    extra = f" (recall {dbs[db]['rounds']['C2']['summary'].get('recall_at_10')})"
                lines.append(f"| {i + 1} | {db}{' ⚠️' if partial else ''} | {_fmt(v)}{extra} | {pts} |")
            missing = [db for db in dbs if db not in {e[0] for e in entries}]
            if missing:
                lines.append(f"\nnot supported / no result: {', '.join(missing)}")
            lines.append("")
        lines += ["## Total points and strengths", "", "| db | total points | 1st place in |", "|---|---|---|"]
        for db in sorted(dbs, key=lambda d: -points[d]):
            lines.append(f"| {db} | {points[db]} | {', '.join(wins[db]) or '-'} |")
        lines += ["", "Note: total points favor DBs that enter many rounds. Use \"1st place in\" to judge strengths, not just the total."]
        out = os.path.join(config.RESULTS_DIR, f"scoreboard_{sz}.md")
        with open(out, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        written.append(out)
    return written
