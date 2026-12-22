"""Builds the result files for round 2.

summarize -> results/<run_id>/summary.md  (short, for reading later) + adds T11 (peak memory) to results.json
compare   -> results/scoreboard_r2_<size>.md (ranks every DB per round, using each DB's latest run)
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
    "T1": ("rows_per_sec", "higher", "rows/s"),
    "T2": ("query_p95_ms", "lower", "ms p95 of T3 queries while ingesting"),
    "T3": ("median_of_medians_ms", "lower", "ms median"),
    "T4": ("median_of_medians_ms", "lower", "ms median"),
    "T5": ("median_of_medians_ms", "lower", "ms median"),
    "T6": ("p50_ms", "lower", "ms p50"),
    "T7": ("median_of_medians_ms", "lower", "ms median"),
    "T8": ("median_of_medians_ms", "lower", "ms median"),
    "T9": ("median_of_medians_ms", "lower", "ms median"),
    "T10": ("compression_ratio", "higher", "x (raw JSON / disk)"),
    "T11": ("peak_total_mb", "lower", "MB peak"),
    "T12": ("seconds", "lower", "s"),
    "T13": ("seconds", "lower", "s until the rows are gone"),
}
ALL_ROUNDS = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "T11", "T12", "T13"]

_UNITS = {"b": 1, "kib": 1024, "mib": 1024 ** 2, "gib": 1024 ** 3, "kb": 1000, "mb": 1000 ** 2, "gb": 1000 ** 3}


def _mem_mb(s):
    m = re.match(r"\s*([\d.]+)\s*([A-Za-z]+)", s or "")
    if not m:
        return None
    return float(m.group(1)) * _UNITS.get(m.group(2).lower(), 1) / 1024 / 1024


def _load(run_dir):
    with open(os.path.join(run_dir, "results.json"), encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------ T11 (from docker stats)
def compute_t11(run_dir):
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
            per[st.get("Name")].append((s.get("phase"), mb, cpu))
            if not st.get("Name", "").startswith("dbrunner"):   # count only the DB container, not the bench client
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
    if isinstance(v, bool):
        return "yes" if v else "NO"
    if isinstance(v, float):
        if v < 1:
            return f"{v:.3f}"
        return f"{v:,.2f}" if v < 1000 else f"{v:,.0f}"
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


def _correct(s):
    if "correct" not in s:
        return ""
    total = s.get("queries", s.get("ops"))
    mark = "" if s.get("all_correct") else " ❌"
    return f", correct {s['correct']}/{total}{mark}"


def key_result(rid, r):
    s = r.get("summary") or {}
    if rid == "T1":
        per = ", ".join(f"{k} {_fmt(s.get(f'{k}_rows_per_sec'))}" for k in config.KINDS if s.get(f"{k}_rows_per_sec"))
        return (f"{_fmt(s.get('rows_per_sec'))} rows/s overall ({_fmt(s.get('rows'))} rows in {_fmt(s.get('total_s'))}s, "
                f"finish {_fmt(s.get('finish_s'))}s; {per}){'' if s.get('counts_ok') else ' ❌ row count mismatch'}")
    if rid == "T2":
        alone = f" (T3 alone: median {_fmt(s.get('t3_alone_median_ms'))} ms)" if s.get("t3_alone_median_ms") else ""
        return (f"queries p50 {_fmt(s.get('query_p50_ms'))} / p95 {_fmt(s.get('query_p95_ms'))} ms over {s.get('queries')} "
                f"queries{alone}; ingest {_fmt(s.get('ingest_rows_per_sec'))} rows/s"
                f"{'' if s.get('counts_ok') else ' ❌ row count mismatch'}")
    if rid == "T4":
        return (f"median {_fmt(s.get('median_of_medians_ms'))} ms/query, accuracy {_fmt(s.get('accuracy'))}"
                f"{_correct(s)}")
    if rid in ("T3", "T5", "T7", "T8", "T9"):
        return (f"median {_fmt(s.get('median_of_medians_ms'))} ms/query, total {_fmt(s.get('total_median_ms'))} ms "
                f"over {s.get('queries')} queries{_correct(s)}")
    if rid == "T6":
        extra = f", stopped by time budget at {s.get('ops')}/{s.get('planned')}" if s.get("stopped_by_budget") else ""
        err = f", errors {s.get('errors')}" if s.get("errors") else ""
        return f"p50 {_fmt(s.get('p50_ms'))} ms, p95 {_fmt(s.get('p95_ms'))} ms{_correct(s)}{extra}{err}"
    if rid == "T10":
        return (f"{_fmt(s.get('mb'))} MB on disk for {_fmt(s.get('raw_json_mb'))} MB raw JSON "
                f"-> ratio {_fmt(s.get('compression_ratio'))}x")
    if rid == "T11":
        return f"idle {_fmt(s.get('idle_total_mb'))} MB, peak {_fmt(s.get('peak_total_mb'))} MB (during {s.get('peak_phase')})"
    if rid == "T12":
        return f"{_fmt(s.get('seconds'))} s"
    if rid == "T13":
        return (f"{_fmt(s.get('seconds'))} s until the rows were gone (command {_fmt(s.get('command_s'))} s), "
                f"deleted {_fmt(s.get('deleted_rows'))} rows{'' if s.get('all_correct') else ' ❌ wrong rows left'}")
    return json.dumps(s)[:150]


def write_summary(run_dir):
    res = _load(run_dir)
    meta = res["meta"]
    t11 = compute_t11(run_dir)
    t1 = res["rounds"].get("T1")
    if t11 and t1 is not None and t1["status"] != "ok":
        res["rounds"]["T11"] = {"name": config.ROUND_NAMES["T11"], "status": "skipped",
                                "note": "skipped because T1 (bulk ingest) failed"}
    elif t11:
        res["rounds"]["T11"] = {"name": config.ROUND_NAMES["T11"], "status": "ok", "summary": t11,
                                "note": "highest memory of the DB container seen in docker stats (sampled every ~0.5 s)"}
    if t11:
        with open(os.path.join(run_dir, "results.json"), "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2, ensure_ascii=False)

    ds = meta.get("dataset", {})
    lines = [f"# {meta['db']} / {meta['size']} - {meta['run_id']}"
             + ("  (QUICK MODE - system test only, not real results)" if meta.get("quick") else ""), "",
             f"- version: {meta.get('server_version')}",
             f"- dataset: {ds.get('counts')}" + (f" - SHORT: {ds.get('short')}" if ds.get("short") else ""),
             f"- durability: {meta.get('durability')}",
             f"- limits: {meta.get('limits', '4 CPU / 6 GB per container')}",
             f"- schema / indexes: {meta.get('indexes')}",
             f"- time: {meta.get('started')} -> {meta.get('finished', 'NOT FINISHED')}", "",
             "| round | status | result |", "|---|---|---|"]
    for rid in ALL_ROUNDS:
        r = res["rounds"].get(rid)
        if not r:
            lines.append(f"| {rid} {config.ROUND_NAMES.get(rid, '')} | not run | |")
            continue
        st = r["status"] + (" ⚠️" if r.get("partial") else "")
        txt = key_result(rid, r) if r["status"] == "ok" else (r.get("note") or "")[:200]
        if r["status"] == "ok" and r.get("note"):
            txt += f" _({r['note']})_"
        txt = txt.replace("\n", " ").replace("|", "/")
        lines.append(f"| {rid} {config.ROUND_NAMES.get(rid, '')} | {st} | {txt} |")

    wrong = []
    for rid in ("T3", "T4", "T5", "T7", "T8", "T9"):
        r = res["rounds"].get(rid)
        for k, d in ((r or {}).get("details") or {}).items():
            if isinstance(d, dict) and d.get("correct") is False:
                wrong.append(f"- {rid} {k}: got {d.get('got', '')[:120]} / want {d.get('want', '')[:120]}")
    if wrong:
        lines += ["", "Answers that did not match (first 20):"] + wrong[:20]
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
        if m.get("round") != 2:            # round-1 results live in the same folder
            continue
        if not m.get("finished") or m.get("quick") or (size and m.get("size") != size):
            continue
        runs.setdefault((m["size"], m["db"]), []).append(r)
    written = []
    for sz in sorted({k[0] for k in runs}):
        # Each round uses the newest run that has a result for that round (runs with -Rounds only replace those rounds)
        dbs = {}
        for (s, db), lst in runs.items():
            if s != sz:
                continue
            merged = {"rounds": {}, "runs": [], "versions": set()}
            for r in sorted(lst, key=lambda x: (x["meta"].get("started") or "", x["meta"]["run_id"])):
                merged["runs"].append(r["meta"]["run_id"])
                merged["rounds"].update(r["rounds"])
                merged["versions"].add(str(r["meta"].get("server_version")))
            merged["limits"] = {r["meta"].get("limits", "4 CPU / 6 GB per container") for r in lst}
            dbs[db] = merged
        all_limits = sorted(set().union(*(d["limits"] for d in dbs.values())))
        lines = [f"# Scoreboard round 2 (telemetry) - size {sz}", "",
                 f"Resource limits: {' | '.join(all_limits)}", "",
                 "| db | version | runs |", "|---|---|---|"]
        lines += [f"| {db} | {', '.join(sorted(d['versions']))} | {', '.join(d['runs'])} |" for db, d in sorted(dbs.items())]
        lines.append("")
        if len(all_limits) > 1:
            lines += ["⚠️ The runs used different resource limits - this is not a fair comparison. Rerun the DBs so every one uses the same limit:", ""]
            lines += [f"- {db}: {' | '.join(sorted(d['limits']))}" for db, d in sorted(dbs.items())]
            lines.append("")
        lines += ["Each round uses the DB's newest finished result for that round. ⚠️ = entered with a workaround. "
                  "❌ = some answers were wrong (the time is shown but it is not a fair win).",
                  "Points: 1st place = number of entrants in that round, then down by 1. Wrong answers or not supported = 0.", ""]
        points = defaultdict(int)
        wins = defaultdict(list)
        for rid in ALL_ROUNDS:
            key, direction, unit = METRICS[rid]
            entries, wrong = [], []
            for db, r in dbs.items():
                rr = r["rounds"].get(rid)
                if not (rr and rr["status"] == "ok" and (rr.get("summary") or {}).get(key) is not None):
                    continue
                s = rr["summary"]
                bad = s.get("all_correct") is False or s.get("counts_ok") is False
                (wrong if bad and rid != "T4" else entries).append((db, s[key], rr.get("partial", False), s))
            entries.sort(key=lambda e: e[1], reverse=(direction == "higher"))
            lines.append(f"## {rid} {config.ROUND_NAMES[rid]} ({unit}, {'higher' if direction == 'higher' else 'lower'} is better)")
            if not entries and not wrong:
                lines += ["(no results)", ""]
                continue
            lines += ["| rank | db | value | points |", "|---|---|---|---|"]
            n = len(entries)
            for i, (db, v, partial, s) in enumerate(entries):
                pts = n - i
                points[db] += pts
                if i == 0:
                    wins[db].append(rid)
                extra = f" (accuracy {_fmt(s.get('accuracy'))})" if rid == "T4" else ""
                lines.append(f"| {i + 1} | {db}{' ⚠️' if partial else ''} | {_fmt(v)}{extra} | {pts} |")
            for db, v, partial, s in wrong:
                lines.append(f"| - | {db}{' ⚠️' if partial else ''} ❌ | {_fmt(v)} | 0 |")
            missing = [db for db in dbs if db not in {e[0] for e in entries + wrong}]
            if missing:
                lines.append(f"\nnot supported / no result: {', '.join(missing)}")
            lines.append("")
        lines += ["## Total points and strengths", "", "| db | total points | 1st place in |", "|---|---|---|"]
        for db in sorted(dbs, key=lambda d: -points[d]):
            lines.append(f"| {db} | {points[db]} | {', '.join(wins[db]) or '-'} |")
        lines += ["", "Note: use \"1st place in\" and the per-round tables to judge strengths, not just the total."]
        out = os.path.join(config.RESULTS_DIR, f"scoreboard_r2_{sz}.md")   # round 1 keeps scoreboard_<size>.md
        with open(out, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        written.append(out)
    return written
