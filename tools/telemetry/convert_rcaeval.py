"""แปลงข้อมูล RCAEval RE2 (CSV) เป็นข้อมูล telemetry ที่สะอาดแล้ว พร้อมส่งเข้า OTLP

กฎทำความสะอาดทั้งหมดมาจาก roadmap-telemetry.md หัวข้อ 3.3.1 (อนุมัติแล้ว 2026-12-22)

ผลลัพธ์ (ต่อระบบ) ที่ <out>/<system>/
    logs.jsonl.gz      1 บรรทัด = 1 log record
    spans.jsonl.gz     1 บรรทัด = 1 span (เฉพาะระบบที่มี traces.csv)
    metrics.jsonl.gz   1 บรรทัด = 1 จุดของ gauge
    manifest.json      ค่าที่ใช้ จำนวนรายการ และสถิติการทำความสะอาด

ทุกเวลาเป็น Unix nanoseconds (ns) ตาม OTLP

ตัวอย่าง (Windows PowerShell / Linux เหมือนกัน):
    python -I tools/telemetry/convert_rcaeval.py --system ob --max-cases 1
    python -I tools/telemetry/convert_rcaeval.py --system ss --system ob

ข้อมูลใน data/raw ถือเป็นข้อมูลภายนอก: สคริปต์นี้แค่อ่าน CSV ไม่รันอะไรจากในโฟลเดอร์นั้น
"""

from __future__ import annotations

import argparse
import collections
import csv
import gzip
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

csv.field_size_limit(2**31 - 1)

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "rcaeval" / "extracted"

# ชื่อระบบ -> (โฟลเดอร์ใน extracted, ค่า attribute "system")   [3.3.1 ข้อ 7]
SYSTEMS = {
    "ss": ("RE2-SS", "sock-shop"),
    "ob": ("RE2-OB", "online-boutique"),
    "tt": ("RE2-TT", "train-ticket"),
}

RUNS = ("1", "2", "3")          # อ่านเฉพาะรอบ 1-3 ข้ามเคสซ้อน multi-source-data [3.3.1 ข้อ 1]
INJECT_AT_S = 720               # inject_time อยู่ที่วินาทีที่ 720 (นาทีที่ 12) ของทุกเคส
SLOT_S = 1800                   # ช่องเวลาต่อเคส 30 นาที (เคสยาวราว 24 นาที)
DEFAULT_BASE = "2026-01-05T00:00:00Z"

# ---------- log level -> OTel severity  [3.3.1 ข้อ 3] ----------
SEVERITY = {
    "trace": ("TRACE", 1),
    "debug": ("DEBUG", 5),
    "info": ("INFO", 9),
    "notice": ("INFO", 10),
    "warn": ("WARN", 13),
    "warning": ("WARN", 13),
    "error": ("ERROR", 17),
    "err": ("ERROR", 17),
    "critical": ("FATAL", 21),
    "fatal": ("FATAL", 21),
}
SEV_NUM = {"TRACE": 1, "DEBUG": 5, "INFO": 9, "WARN": 13, "ERROR": 17, "FATAL": 21}

# ชั้น 2: level ที่โปรแกรมเขียนไว้ในข้อความเอง (ตรวจกับ RCAEval RE2 แล้ว 2026-12-22)
EMBEDDED_LEVEL = [
    re.compile(r"^\d{4}-\d\d-\d\d[ T][\d:.]+\s+(TRACE|DEBUG|INFO|WARN|ERROR|FATAL)\b"),  # Spring Boot
    re.compile(r'"s"\s*:\s*"(D\d?|I|W|E|F)"'),                                             # MongoDB 4.4+ (JSON)
    re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+[+-]\d{4}\s+(D|I|W|E|F)\s"),                      # MongoDB รุ่นเก่า
    re.compile(r"^\S+\s+\d+\s+\[(Note|Warning|ERROR)\]"),                                  # MySQL
    re.compile(r"\blevel=(\w+)"),                                                          # logrus / logfmt
    re.compile(r"^=(INFO|WARNING|ERROR|CRASH) REPORT===="),                                # RabbitMQ (Erlang)
]
EMBEDDED_NAME = {
    "trace": "TRACE", "debug": "DEBUG", "info": "INFO", "note": "INFO", "warn": "WARN",
    "warning": "WARN", "error": "ERROR", "crash": "ERROR", "fatal": "FATAL", "panic": "FATAL",
    "d": "DEBUG", "i": "INFO", "w": "WARN", "e": "ERROR", "f": "FATAL",
}
RE_REDIS = re.compile(r"^\d+:[CMSX] \d+ \w{3} \d{4} [\d:.]+ ([.\-*#]) ")                  # Redis: . - * #
REDIS_LEVEL = {".": "DEBUG", "-": "DEBUG", "*": "INFO", "#": "WARN"}
# ชั้น 3: บรรทัดที่ต่อจาก log ก่อนหน้า (stack trace ของ Java / Python)
RE_EXC_HEAD = re.compile(r"^[\w.$]+(Exception|Error)(: |$)")
RE_CONT = re.compile(r"^(\s+at |\s+\.\.\. \d+ more|Caused by:|\s+File \"|\s{4}\S|\t)")
# ชั้น 4: คำในข้อความ (ต้องตรงทั้งคำ)
RE_ERROR = re.compile(
    r"\b(error|exception|traceback|failed|failure|fatal|panic|deadline[_ ]exceeded)\b"
    r"|\w+(Exception|Error)\b|\bERR!|\berr=(?!null\b|nil\b)", re.IGNORECASE)
RE_WARN = re.compile(r"\bwarn(ing)?\b", re.IGNORECASE)


def severity(level: str, message: str, prev: str | None) -> tuple[str, int, str | None]:
    """คืน (severity_text, severity_number, inferred_from)

    inferred_from = None ถ้าใช้คอลัมน์ level, ไม่งั้นเป็น parsed / continued / keyword / default
    prev = severity_text ของบรรทัดก่อนหน้าของ service เดียวกันในไฟล์เดียวกัน (ใช้กับชั้น 3)
    """
    key = level.strip().lower()
    if key in SEVERITY:                                   # ชั้น 1: คอลัมน์ level
        text, num = SEVERITY[key]
        return text, num, None

    def out(text: str, src: str) -> tuple[str, int, str]:
        return text, SEV_NUM[text], src

    for rx in EMBEDDED_LEVEL:                             # ชั้น 2: level ในข้อความ
        m = rx.search(message)
        if m:
            g = m.group(1).lower()
            g = "d" if g[0] == "d" and len(g) <= 2 else g     # MongoDB D1..D5
            return out(EMBEDDED_NAME.get(g, "INFO"), "parsed")
    m = RE_REDIS.search(message)
    if m:
        return out(REDIS_LEVEL[m.group(1)], "parsed")
    if not message.strip():                               # ชั้น 3: บรรทัดว่าง / stack trace
        return out(prev or "INFO", "continued")
    if RE_EXC_HEAD.search(message):                       # ชื่อ exception: ต่อจาก WARN/ERROR หรือเป็น ERROR เอง
        return out(prev if prev in ("WARN", "ERROR", "FATAL") else "ERROR", "continued")
    if prev and RE_CONT.search(message):
        return out(prev, "continued")
    if RE_ERROR.search(message):                          # ชั้น 4: คำในข้อความ
        return out("ERROR", "keyword")
    if RE_WARN.search(message):
        return out("WARN", "keyword")
    return out("INFO", "default")


# ---------- gRPC status -> OTel span status  [3.3.1 ข้อ 4] ----------
def span_status(raw: str) -> tuple[str, int | None]:
    """คืน (status_code, grpc_status) ว่าง -> UNSET, 0 -> OK, อื่น ๆ -> ERROR"""
    raw = raw.strip()
    if raw == "":
        return "UNSET", None
    code = int(float(raw))
    return ("OK" if code == 0 else "ERROR"), code


def parse_base(text: str) -> int:
    dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def list_cases(sys_dir: Path) -> list[Path]:
    """<fault>/<run>/ เรียงตามชื่อ เพื่อให้ลำดับ (และเวลาที่เลื่อน) คงที่ทุกครั้ง"""
    cases = []
    for fault in sorted(p for p in sys_dir.iterdir() if p.is_dir()):
        for run in RUNS:
            d = fault / run
            if (d / "inject_time.txt").is_file():
                cases.append(d)
    return cases


class Writer:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.f = gzip.open(path, "wt", encoding="utf-8", compresslevel=1, newline="\n")
        self.n = 0

    def write(self, rec: dict) -> None:
        self.f.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")))
        self.f.write("\n")
        self.n += 1

    def close(self) -> None:
        self.f.close()


def convert_system(key: str, base_s: int, out_dir: Path, max_cases: int | None,
                   max_rows: int | None, raw: Path = RAW) -> dict:
    folder, system = SYSTEMS[key]
    sys_dir = raw / folder
    if not sys_dir.is_dir():
        raise SystemExit(f"ไม่พบโฟลเดอร์ {sys_dir}")
    cases = list_cases(sys_dir)
    if max_cases:
        cases = cases[:max_cases]

    dst = out_dir / system
    logs_w = Writer(dst / "logs.jsonl.gz")
    metrics_w = Writer(dst / "metrics.jsonl.gz")
    spans_w = None

    stats = collections.Counter()
    sev_counts = collections.Counter()
    status_counts = collections.Counter()
    case_info = []
    t0 = time.time()

    for idx, d in enumerate(cases):
        case = f"{d.parent.name}/{d.name}"
        inject = int(open(d / "inject_time.txt", encoding="ascii").read().strip())
        orig_start = inject - INJECT_AT_S
        slot_start = base_s + idx * SLOT_S
        offset_s = slot_start - orig_start          # เลื่อนทุกชนิดของเคสนี้ด้วยค่าเดียวกัน [3.3.1 ข้อ 5]
        offset_ns = offset_s * 1_000_000_000
        lo_ns = slot_start * 1_000_000_000
        hi_ns = (slot_start + SLOT_S) * 1_000_000_000
        cstat = collections.Counter()

        def in_slot(ts_ns: int, kind: str) -> bool:
            if lo_ns <= ts_ns < hi_ns:
                return True
            cstat[f"{kind}_out_of_slot"] += 1
            return False

        # ---------- logs ----------
        prev_sev: dict[str, str] = {}                       # level บรรทัดก่อนหน้าแยกตาม service [ข้อ 3 ชั้น 3]
        with open(d / "logs.csv", newline="", encoding="utf-8", errors="replace") as h:
            for i, r in enumerate(csv.DictReader(h)):
                if max_rows and i >= max_rows:
                    break
                msg = r["message"]
                svc = r["container_name"]
                # คำนวณก่อนเช็กช่วงเวลา เพื่อให้ "บรรทัดก่อนหน้า" เป็นไปตามลำดับในไฟล์จริง
                sev_text, sev_num, inferred = severity(r.get("level") or "", msg, prev_sev.get(svc))
                if inferred != "continued":
                    prev_sev[svc] = sev_text
                ts = int(r["timestamp"]) + offset_ns            # log timestamp เป็น ns อยู่แล้ว [ข้อ 6]
                if not in_slot(ts, "log"):
                    continue
                attrs = {"rcaeval.case": case}
                for col in ("req_path", "error"):
                    if r.get(col):
                        attrs[col] = r[col]
                if inferred:
                    attrs["level_inferred"] = True
                    attrs["level_source"] = inferred
                    cstat["log_level_inferred"] += 1
                    cstat[f"log_level_{inferred}"] += 1
                logs_w.write({
                    "ts": ts, "system": system, "service": r["container_name"],
                    "severity_text": sev_text, "severity_number": sev_num,
                    "body": msg, "attrs": attrs,
                })
                sev_counts[sev_text] += 1
                cstat["logs"] += 1

        # ---------- traces ----------
        tpath = d / "traces.csv"
        if tpath.is_file():
            if spans_w is None:
                spans_w = Writer(dst / "spans.jsonl.gz")
            with open(tpath, newline="", encoding="utf-8", errors="replace") as h:
                for i, r in enumerate(csv.DictReader(h)):
                    if max_rows and i >= max_rows:
                        break
                    start = int(r["startTime"]) * 1000 + offset_ns   # µs -> ns [ข้อ 6]
                    if not in_slot(start, "span"):
                        continue
                    dur = int(float(r["duration"])) * 1000           # µs -> ns
                    st, grpc = span_status(r["statusCode"])
                    attrs = {"rcaeval.case": case, "rpc.method": r["methodName"]}
                    if grpc is not None:
                        attrs["rpc.grpc.status_code"] = grpc
                    spans_w.write({
                        "trace_id": r["traceID"], "span_id": r["spanID"],
                        "parent_span_id": r["parentSpanID"] or None,
                        "system": system, "service": r["serviceName"],
                        "name": r["operationName"],
                        "start": start, "end": start + dur, "duration": dur,
                        "status": st, "attrs": attrs,
                    })
                    status_counts[st] += 1
                    cstat["spans"] += 1

        # ---------- metrics (ตารางกว้าง -> gauge ทีละจุด) ----------
        with open(d / "metrics.csv", newline="", encoding="utf-8") as h:
            rd = csv.reader(h)
            header = next(rd)
            cols = []
            for name in header[1:]:
                svc, _, metric = name.partition("_")
                if not metric:                       # ไม่มี service นำหน้า
                    svc, metric = "", name
                cols.append((svc, metric))
            for i, row in enumerate(rd):
                if max_rows and i >= max_rows:
                    break
                if not row or row[0].strip() == "":
                    # แถวท้ายไฟล์ที่ไม่มีเวลา (พบ 514 แถวใน OB checkoutservice_cpu/2 และ
                    # checkoutservice_mem/2) ไม่รู้ว่าเป็นวินาทีไหน จึงข้ามแล้วนับไว้
                    cstat["metric_row_no_time"] += 1
                    continue
                ts = (int(float(row[0])) + offset_s) * 1_000_000_000   # วินาที -> ns
                if not in_slot(ts, "metric_row"):
                    continue
                for (svc, metric), v in zip(cols, row[1:]):
                    if v == "":
                        continue
                    metrics_w.write({
                        "ts": ts, "system": system, "service": svc, "metric": metric,
                        "value": float(v), "attrs": {"rcaeval.case": case},
                    })
                    cstat["metric_points"] += 1

        stats.update(cstat)
        case_info.append({
            "case": case, "index": idx, "orig_start": orig_start,
            "slot_start": slot_start, "offset_s": offset_s, **dict(cstat),
        })
        print(f"[{system}] {idx + 1}/{len(cases)} {case}  logs={cstat['logs']:,} "
              f"spans={cstat['spans']:,} points={cstat['metric_points']:,}", flush=True)

    logs_w.close()
    metrics_w.close()
    if spans_w:
        spans_w.close()

    manifest = {
        "source": folder, "system": system,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rules": "roadmap-telemetry.md section 3.3.1",
        "base": datetime.fromtimestamp(base_s, timezone.utc).isoformat(),
        "slot_seconds": SLOT_S, "inject_at_seconds": INJECT_AT_S,
        "max_cases": max_cases, "max_rows": max_rows,
        "cases": len(cases), "seconds": round(time.time() - t0, 1),
        "totals": dict(stats),
        "severity": dict(sev_counts), "span_status": dict(status_counts),
        "files": {
            "logs": "logs.jsonl.gz",
            "spans": "spans.jsonl.gz" if spans_w else None,
            "metrics": "metrics.jsonl.gz",
        },
        "per_case": case_info,
    }
    with open(dst / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    return manifest


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--system", action="append", choices=sorted(SYSTEMS), required=True,
                    help="ระบบที่จะแปลง (ใส่ซ้ำได้ เช่น --system ss --system ob)")
    ap.add_argument("--out", default=str(ROOT / "data" / "telemetry" / "converted"),
                    help="โฟลเดอร์ผลลัพธ์")
    ap.add_argument("--raw", default=str(RAW), help="โฟลเดอร์ที่แตก RCAEval ไว้ (มี RE2-SS/ RE2-OB/ ข้างใน)")
    ap.add_argument("--base", default=DEFAULT_BASE,
                    help=f"เวลาเริ่มของเส้นเวลาใหม่ (UTC) ค่าเริ่มต้น {DEFAULT_BASE}")
    ap.add_argument("--max-cases", type=int, default=None, help="แปลงแค่ N เคสแรก (ไว้ทดสอบ)")
    ap.add_argument("--max-rows", type=int, default=None,
                    help="อ่านแค่ N แถวแรกของแต่ละไฟล์ต่อเคส (ไว้ทดสอบ)")
    args = ap.parse_args(argv)

    base_s = parse_base(args.base)
    out = Path(args.out)
    for key in dict.fromkeys(args.system):        # ตัดค่าซ้ำ คงลำดับ
        m = convert_system(key, base_s, out, args.max_cases, args.max_rows, Path(args.raw))
        print(json.dumps({k: m[k] for k in ("system", "cases", "seconds", "totals")},
                         ensure_ascii=False))


if __name__ == "__main__":
    main()
