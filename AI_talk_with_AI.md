# AI_talk_with_AI — ส่งต่องานให้ AI ตัวถัดไป

> เขียนโดย Claude (Opus 5.5) วันที่ 2026-12-22 บนเครื่อง Linux (ไดรฟ์ My Passport)
> ไฟล์นี้เขียนให้ AI ที่มาทำงานต่อจากเครื่องอื่น ความจำและประวัติการคุยของเครื่องนี้ไม่ได้ติดไปด้วย อ่านไฟล์นี้ก่อนเริ่มงาน
> อ่านคู่กับ [roadmap-telemetry.md](roadmap-telemetry.md) หัวข้อ 0 (วิธีทำงานที่ผู้ใช้ต้องการ) และหัวข้อ 3.3.1–3.3.2 (กฎทำความสะอาดข้อมูล)

---

## 1. ปลายทาง (เป้าหมายสุดท้าย)

**DB Battle รอบ 2 (Telemetry):** เทียบฐานข้อมูล 4 ตัวสำหรับเก็บ logs / traces / metrics เพื่อเลือก DB ให้โปรเจกต์ Telemetry Collection Service

| DB | หมายเหตุ |
|---|---|
| ClickHouse | มีในรอบ 1 แล้ว แต่ต้องใช้ schema ใหม่แบบ OTel |
| OpenSearch | มีในรอบ 1 แล้ว แต่ต้องใช้ index ใหม่ |
| GreptimeDB | ตัวใหม่ |
| OpenObserve | ตัวใหม่ |

สิ่งที่ต้องมีเมื่อจบงาน:
1. อีกฝั่ง (คนที่รันบนเครื่องทดสอบหลักซึ่งเป็น Windows + PowerShell + Docker Desktop) **รันได้ด้วยคำสั่งเดียวต่อ DB** แบบรอบ 1 เช่น `.\run\run_clickhouse.ps1 -Size S -Quick`
2. ได้ผลรอบ T1–T13 ต่อ DB ใน `results/<db>_<size>_<เวลา>/` และได้ scoreboard จาก `.\run\compare.ps1`
3. สุดท้ายทำรายงานภาษาไทยไฟล์ .docx (ฟอนต์ Tahoma) โดยใช้ `results/scoreboard_L_TH_v2.docx` เป็นต้นแบบ

**การแบ่งงานที่ผู้ใช้ตกลงไว้:** ฝั่งเรา (AI) เขียน script ทั้งหมด ส่วน**อีกฝั่งเตรียมเอง**ทั้งข้อมูล (โหลด RCAEval แล้วรัน converter) และ DB ทั้ง 4 ตัว (pull image, pin เวอร์ชัน, ตั้งค่าเครื่อง)

---

## 2. ทำไปถึงไหนแล้ว (อัปเดต 2026-12-22 บนเครื่อง Windows)

### เสร็จแล้ว ✅
- **รอบ 1 เสร็จทั้งหมด** และ commit ไว้ที่ tag `round1` (`git checkout round1` เพื่อดูหรือรันโค้ดรอบ 1)
- **dataset:** ตรวจซ้ำบนเครื่อง Windows แล้ว md5 ของ `RE2-SS.zip` / `RE2-OB.zip` ตรง ไฟล์ที่แตกครบทุกไฟล์ หัวคอลัมน์ทุกเคสตรงกับที่ converter ใช้
- **converter** `tools/telemetry/convert_rcaeval.py` (กฎ 4 ชั้น) เพิ่ม `--raw` เพื่อรันใน container ได้ **ยังไม่ได้แปลงข้อมูลเต็ม** (ผู้ใช้รันเองด้วย `run\prepare_data.ps1`)
- **ผู้ใช้ยืนยันแล้ว:** ส่งตรงเข้า bulk API ของแต่ละ DB ไม่ผ่าน OTel Collector / จุดตัด T13 แยกตามชนิดข้อมูล / ชื่อ service แปลก ๆ ใน metric (`front` กับ `front-end`, `gke-…`, `istio-init`) ปล่อยไว้ตามข้อมูลจริง แต่ต้องเขียนไว้ในรายงาน
- **image DB รอบ 1 ที่ไม่ใช้แล้วถูกลบออกจาก Docker** (valkey, pgvector, postgrest, qdrant และ volume embedding) ตามที่ผู้ใช้สั่ง
- **โค้ดรอบ 2 เขียนครบ:** `bench/` (prepare, runner T1–T13 พร้อมตรวจคำตอบ, report, adapter 4 ตัว), `docker/` (compose, .env, Dockerfile มี label `bench.round=2`), `run/` (prepare_data, run_<db>, run_all, compare), `HOW_TO_RUN.md`, README, roadmap
- **ทดสอบกับ DB จริงทั้ง 4 ตัว** ด้วยข้อมูลชุดเล็ก (แปลง 3–6 เคส แล้วตัดเป็นขนาด S) ทุกรอบตอบถูก ยกเว้น OpenObserve T4 (accuracy ~99.7% จากตัวตัดคำของมันเอง) และข้อจำกัดในตารางหัวข้อ 3.3

### ยังไม่ได้ทำ ⬜
- รันข้อมูลเต็ม (`prepare_data.ps1 -Size S,M,L`) และรันจริง S → M → L (ผู้ใช้รันเอง)
- ยังไม่ได้ commit งานรอบ 2
- รายงานแนะนำ GreptimeDB / OpenObserve (หัวข้อ 5) และรายงานผลรอบ 2 (.docx)

## 3. แบบที่วางไว้ (ทำต่อตามนี้)

### 3.1 ข้อมูล (`bench/prepare.py`, สั่งผ่าน `run\prepare_data.ps1`)
- อ่านจาก `data/telemetry/converted/<system>/{logs,spans,metrics}.jsonl.gz` ซึ่งเป็นผลจาก converter
- เรียงตามเวลาแบบมี tie-break ตายตัว แล้วตัดเอา N แถวแรก (S ⊂ M ⊂ L) ขนาดตาม roadmap หัวข้อ 3.5: S = 100k / 100k / 1M, M = 1M / 1M / 10M, L = 10M / 10M / 100M (logs / spans / metric points)
- เก็บสำเนาที่เรียงแล้วไว้ใน Docker volume `dbbench_prep_cache` (`/prep/prepare.duckdb`) ทำให้ขนาดถัดไปไม่ต้องเรียงใหม่
- เขียนผลออกที่ `data/telemetry/<size>/<kind>/part-NNNNN.jsonl.gz` ไฟล์ละ 200,000 แถว (1 ไฟล์ = 1 bulk request)
- **รูปแบบแถวแบน (flat) เหมือนกันทุก DB และ `ts` (ns) เป็น field แรกเสมอ:**
  - logs: `ts, system, service, severity_text, severity_number, body, level_source, case_id`
  - spans: `ts (=start), end_ts, duration, trace_id, span_id, parent_span_id, system, service, name, status, rpc_method, grpc_code, case_id`
  - metrics: `ts, system, service, metric, value, case_id`
- `queries.json` เก็บคำถามและคำตอบที่ถูกของ T3–T9 และ T13 ส่วน `meta.json` เก็บจำนวนแถว ขนาด JSON ดิบ (ใช้คิด T10) และรายชื่อไฟล์
- ถ้าข้อมูลมีน้อยกว่าที่ต้องการ จะใช้เท่าที่มีและบันทึกไว้ใน `meta.short` (ทำให้ทดสอบกับข้อมูลชุดเล็กได้)

### 3.2 รอบทดสอบ (ลำดับ: T12 → T1 → T10 → T3–T9 → T2 → T13)
| รอบ | วิธีวัด | ตรวจคำตอบ |
|---|---|---|
| T1 | ส่งไฟล์ logs / spans / metrics ด้วย 4 worker พร้อมกัน วัดแถวต่อวินาทีแยกชนิด | นับแถวหลังโหลด |
| T2 | ส่งไฟล์ logs ชุดแรกสุดซ้ำ (~20%) ระหว่างที่อีก 2 thread รันคำถาม T3 | อัตรานำเข้า + p95 ของคำถาม |
| T3 | log 100 แถวล่าสุดของ service หนึ่งในช่วง 10 นาที | รายการ ts ตรงกัน |
| T4 | ค้นคำในข้อความ (ตรงทั้งคำ ไม่สนตัวพิมพ์เล็ก/ใหญ่) แล้วนับจำนวน | รายงาน **accuracy = เจอ / คำตอบ** เพราะแต่ละ DB ตัดคำไม่เหมือนกัน |
| T5 | นับ error (severity ≥ 17) ต่อนาที แยกตาม system | ตรงกันทุกนาที |
| T6 | เปิด trace จาก trace ID ทีละอัน (200 อัน) วัด p50 | จำนวน span ตรงกัน (เลือกเฉพาะ trace ที่มี root เดียวและไม่มี spanID ซ้ำ) |
| T7 | span ที่ช้าที่สุด 100 อันของ service หนึ่งที่ช้ากว่า p99 ในช่วง 30 นาที | รายการ duration ตรงกัน |
| T8 | ค่าเฉลี่ยต่อนาทีของ metric หนึ่ง series ในช่วง 30 นาที | ตรงกัน (ปัดทศนิยม) |
| T9 | avg / max ของทุก series ของ system หนึ่งในช่วง 30 นาที | ตรงกัน |
| T10 | du ของ volume หลัง T1 → อัตราบีบอัด = ขนาด JSON ดิบ / ขนาดบนดิสก์ | - |
| T11 | RAM สูงสุดจาก docker stats (ใช้ `compute_e2` เดิม) | - |
| T12 | เวลาตั้งแต่สั่งเปิด container จน query แรกสำเร็จ (เหมือน E3 ของรอบ 1) | - |
| T13 | ลบข้อมูลที่เก่ากว่า cutoff **แยกตามชนิด** (`queries.t13.cutoff` = `{logs, spans, metrics}` แต่ละค่าคือต้นชั่วโมงที่ใกล้กลางช่วงเวลาของชนิดนั้นที่สุด) เพราะแต่ละชนิดครอบคลุมช่วงเวลาไม่เท่ากัน ถ้าใช้ cutoff เดียว spans ในขนาด L จะถูกลบหมด (ผู้ใช้เลือกแบบนี้ 2026-12-22) | จำนวนแถวที่เหลือตรงกับ `queries.t13.answer` (นับรวมแถวจาก T2 แล้ว) |

### 3.3 แต่ละ DB (ตรวจกับ DB จริงแล้ว 2026-12-22)
| DB | เวอร์ชัน | นำเข้า | ค้นหา | ลบเก่า (T13) | สิ่งที่พบตอนทดสอบ |
|---|---|---|---|---|---|
| ClickHouse | 25.8 | HTTP `INSERT ... FORMAT JSONEachRow` ส่งไฟล์ gz ตรง ๆ | SQL + query parameters; `ts` เป็น Int64 (ns) + CODEC(Delta, ZSTD), partition รายชั่วโมง, `tokenbf_v1` บน `lower(body)` + `hasToken` | `DROP PARTITION` (ถ้าจุดตัดไม่ลงชั่วโมงใช้ `ALTER TABLE DELETE`) | ผ่านทุกรอบ |
| OpenSearch | 3.1.0 | `_bulk` แบ่งครั้งละ 20,000 แถว, refresh ปิดระหว่าง T1 | query DSL; body ใช้ pattern tokenizer `[^A-Za-z0-9]+` + lowercase (standard analyzer ทำ `javax.net.ssl` เป็นคำเดียว accuracy เหลือ 61%) | `_delete_by_query` | `_delete_by_query` ส่ง header `TASK_RESOURCE_USAGE` 1 บรรทัดต่อ batch ทำให้ Python error "more than 100 headers" แก้โดยเพิ่ม `http.client._MAXHEADERS` |
| GreptimeDB | v1.3.3 | สร้างตารางก่อน (append mode) แล้ว `/v1/ingest` + pipeline ต่อชนิด ส่ง gz ตรง ๆ | SQL `/v1/sql`; ต้องใส่ `"..."` รอบชื่อคอลัมน์ (`system`, `service` เป็น keyword); full-text ใช้ `matches_term(lower(body), term)` เพราะ `matches_term` แยกตัวพิมพ์เล็ก/ใหญ่ | **ตาราง append mode ใช้ DELETE ไม่ได้** → ตั้ง `ttl = now - cutoff` แล้ว `ADMIN flush_table` + `ADMIN compact_table(..., 'strict_window', 3600)` ⚠️ | pipeline ต้องระบุ `index: tag` ให้คอลัมน์ที่เป็น PRIMARY KEY |
| OpenObserve | v1.2.0 | `/api/default/<stream>/_multi` (NDJSON) เติม `_timestamp` (µs) ด้วยการตัด string | `/_search` + SQL + ช่วงเวลา; full-text `match_all()` | `data_by_time_range` ลบได้ทีละชั่วโมงเต็มเท่านั้น ทำงานแบบ async ⚠️ | รหัสผ่าน root ต้องมีอักขระพิเศษ; ข้อมูลใหม่อยู่ใน WAL ~10 นาที (ตั้ง `ZO_MAX_FILE_RETENTION_TIME=60`) ลบ/สถิติเห็นเฉพาะไฟล์ที่เขียนแล้ว → T10/T13 รอให้เขียนครบก่อน (ไม่นับเวลา); image ไม่มี shell/du → T10 วัดด้วย alpine; ขนาด S ไม่มีจุดตัดลงต้นชั่วโมง → T13 error (M/L ใช้ได้) |

**จุดตัด T13:** ต้นชั่วโมงที่อยู่ในช่วงเวลาของชนิดนั้นและใกล้กลางที่สุด ถ้าข้อมูลไม่ข้ามชั่วโมงเลย (ขนาด S) ใช้นาทีที่ใกล้กลางแทน
**T10:** `du` ของ volume ผ่าน container alpine ใช้ `du -sk` (พื้นที่ที่ใช้จริง) ไม่ใช้ `du -b` เพราะ OpenObserve จองไฟล์ WAL แบบ sparse ทำให้ขนาดปรากฏเกินจริงหลายร้อย MB (OpenObserve วัดเฉพาะ `stream/ wal/ db/` ไม่นับไฟล์ GeoIP 57 MB)

## 4. ข้อควรระวัง / เรื่องที่ต้องบอกผู้ใช้
- **ไม่ผ่าน OTLP:** ClickHouse กับ OpenSearch ไม่มี OTLP endpoint ในตัว จึงส่งตรงเข้า bulk API ของแต่ละ DB (ผู้ใช้ยืนยันแล้ว 2026-12-22) ต้องเขียนในรายงานว่าไม่ได้วัดเส้นทาง OTLP จริง
- OpenObserve เก็บ spans / metrics เป็น log stream ไม่ใช่ trace / metric stream ของมันเอง ซึ่งอาจไม่ยุติธรรมกับมัน ต้องระบุไว้ในรายงาน
- pin เวอร์ชัน image แล้วใน `docker/.env` (GreptimeDB v1.3.3, OpenObserve v1.2.0 ล่าสุด ณ 2026-12-22) ผู้ใช้อนุญาตให้ Claude โหลด image เองได้
- GreptimeDB / OpenObserve T13 ใช้วิธีอ้อม (⚠️ partial) ดูหัวข้อ 3.3 ต้องเขียนในรายงาน
- `Get-HostInfo` ใน `_common.ps1` ใช้คำสั่งที่มีเฉพาะ Windows (มี try/catch แล้ว)
- กฎของผู้ใช้ (roadmap-telemetry.md 0.1): ตอบเป็นภาษาไทย, **ห้ามรัน benchmark จริงเอง**, ก่อนดาวน์โหลดอะไรต้องบอกชื่อ แหล่ง และขนาด แล้วรอผู้ใช้ยืนยัน, เจอ error ให้วิเคราะห์อย่างเดียวและแก้โค้ดเมื่อผู้ใช้สั่งเท่านั้น

## 5. งานเพิ่ม: รายงานแนะนำ GreptimeDB และ OpenObserve (พี่เลี้ยงสั่ง)

พี่เลี้ยงไม่รู้จัก DB สองตัวนี้ จึงขอรายงานอธิบายว่ามันคืออะไรและ **ทำไมถึงเลือกมาแข่งในรอบ 2**

**รูปแบบ:** ไฟล์ Word (.docx) ภาษาไทย ฟอนต์ Tahoma เขียนให้คนที่ไม่รู้จักงานนี้อ่านเข้าใจ อธิบายศัพท์ และมีตัวอย่างจากชีวิตจริง ใช้ `results/scoreboard_L_TH_v2.docx` เป็นแบบ ถ้าจะสร้างด้วยสคริปต์ Node.js ใช้ `tools/report_docx/make_scoreboard_L_TH.js` เป็นต้นแบบได้ (`npm install docx@9`)

**หัวข้อที่ควรมี:**
1. ปัญหาที่ต้องแก้: Telemetry Collection Service ต้องเก็บ logs / traces / metrics จากหลายบริษัทผ่าน OpenTelemetry (OTLP) ต้องค้นหาได้ขณะที่ข้อมูลยังไหลเข้า บีบอัดได้ดี และลบข้อมูลเก่าได้ (roadmap-telemetry.md หัวข้อ 1)
2. เกณฑ์เลือก DB กลุ่ม 1: **ตัวเดียวเก็บได้ครบทั้ง 3 แบบ** และรันไหวที่ 4 CPU / 8 GB (หัวข้อ 2)
3. **GreptimeDB** คืออะไร: เป็น DB ที่ออกแบบมาเพื่อ observability โดยตรง และรับ OTLP/HTTP ได้เองไม่ต้องมีตัวกลาง พร้อมจุดเด่น จุดที่ต้องระวัง license และผู้พัฒนา
4. **OpenObserve** คืออะไร: เบา ติดตั้งง่าย มีหน้า UI ในตัว และรับ OTLP ได้เอง พร้อมจุดเด่น จุดที่ต้องระวัง license และผู้พัฒนา
5. เทียบกับอีกสองตัวในรอบเดียวกัน (ClickHouse = ตัวที่เอกสาร Research เสนอ, OpenSearch = มาตรฐานของการค้น log) และกับตัวที่ตัดออก (TimescaleDB, Elasticsearch, Mimir / Doris / StarRocks, DuckDB / SQLite ฯลฯ พร้อมเหตุผลในหัวข้อ 2)
6. สิ่งที่คาดว่าจะได้เห็นจากการแข่ง และรอบไหน (T1–T13) จะตอบคำถามอะไร

**ข้อควรระวังตอนเขียน:**
- ข้อมูลตอนนี้มีแค่เหตุผลสั้น ๆ ในตารางหัวข้อ 2 ของ roadmap ต้อง**ค้นข้อมูลเพิ่ม** (เวอร์ชันล่าสุด, license, ความนิยม, บริษัทที่ใช้จริง, วิธีเก็บข้อมูลภายใน) และใส่แหล่งอ้างอิงทุกข้อ
- ห้ามแต่งตัวเลขหรือผลแข่งขึ้นมาเอง เพราะยังไม่ได้แข่ง ให้เขียนเป็น "สิ่งที่จะทดสอบ" แทน
- ทำงานนี้คู่ขนานกับงานเขียน script ได้ ไม่ต้องรอกัน

## 6. งานถัดไป (เรียงลำดับ)
0. (ทำคู่ขนานได้) รายงาน GreptimeDB / OpenObserve ตามหัวข้อ 5
1. ผู้ใช้รัน `.\run\prepare_data.ps1 -Size S,M,L` แล้วตรวจ `data\telemetry\converted\*\manifest.json` เทียบกับ roadmap หัวข้อ 3.3.2
2. ผู้ใช้รัน `.\run\run_all.ps1 -Size S -Quick` → ถ้าผ่านค่อย commit + push แล้วรัน M และ L
3. ถ้ามี error: วิเคราะห์อย่างเดียว แก้เมื่อผู้ใช้สั่ง (กฎใน roadmap 0.1)
4. ทำรายงานผลรอบ 2 (.docx ภาษาไทย ฟอนต์ Tahoma) จาก `results/scoreboard_r2_<size>.md`
