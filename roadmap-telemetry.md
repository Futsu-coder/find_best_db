# Roadmap: DB Battle รอบ 2 — Telemetry (Logs / Traces / Metrics)

> ต่อจากรอบแรก: [docs/round1/roadmap.md](docs/round1/roadmap.md) · ผลรอบแรก: [results/scoreboard_L.md](results/scoreboard_L.md), [results/scoreboard_L_TH_v2.docx](results/scoreboard_L_TH_v2.docx)
> เกี่ยวข้อง: [hardware-constraints.md](hardware-constraints.md) · โปรเจกต์ที่จะนำผลไปใช้: `E:\Shared\Intern\Telemetry Collection Service`
> อัปเดตล่าสุด: 2026-12-22

ระยะเวลาเป็น **การประมาณ** (นับเป็นวันทำงาน)

---

## 0. สำหรับ Claude ที่เปิดไฟล์นี้จากเครื่องอื่น (อ่านก่อนเริ่มงาน)

หัวข้อนี้เขียนไว้ให้ Claude ที่ทำงานต่อจากเครื่องคอมพิวเตอร์เครื่องอื่น เพราะความจำ (memory) และประวัติการคุยของเครื่องเดิมไม่ได้ติดมาด้วย

### 0.1 วิธีทำงานที่ผู้ใช้ต้องการ (สำคัญ)

| กฎ | รายละเอียด |
|---|---|
| ตอบเป็นภาษาไทยเสมอ | แม้ผู้ใช้จะพิมพ์ภาษาอังกฤษ ศัพท์เทคนิคใส่ภาษาอังกฤษในวงเล็บได้ |
| ห้ามรันสคริปต์ benchmark จริงเอง | ผู้ใช้รันเองที่ PowerShell (`run\run_<db>.ps1`) Claude ทำได้แค่ทดสอบด้วยข้อมูลเล็ก ๆ หรือเช็ก syntax/คำสั่ง |
| เจอ error ให้วิเคราะห์อย่างเดียว | หาสาเหตุและเสนอทางแก้ แต่ห้ามแก้โค้ดจนกว่าผู้ใช้จะสั่ง |
| ไอเดียที่ผู้ใช้แค่ถาม ("ถ้า...ล่ะ") | คุยกันก่อน ห้ามลงมือแก้ไฟล์จนกว่าจะสั่งชัดเจน |
| ก่อนดาวน์โหลดไฟล์ทุกครั้ง | แจ้งชื่อไฟล์ แหล่ง และขนาด แล้วรอผู้ใช้ยืนยัน |
| เอกสารสำหรับคนอื่นอ่าน | เขียนให้คนที่ไม่รู้จักงานนี้อ่านเข้าใจ อธิบายศัพท์ มีตัวอย่างจากชีวิตจริง (ดูแบบใน `results\scoreboard_L_TH_v2.docx`) |
| รายงานสรุปผล | ทำเป็นไฟล์ Word (.docx) ภาษาไทย ฟอนต์ Tahoma |

### 0.2 งานนี้คืออะไร

- **รอบแรก (เสร็จแล้ว):** เทียบฐานข้อมูล 8 ตัว (SQLite, DuckDB, PostgreSQL, Supabase REST, ClickHouse, OpenSearch, Qdrant, Valkey) ด้วยข้อมูลร้านค้า (users / products / orders) ขนาด S, M, L ผลอยู่ใน `results\`
- **รอบสอง (ไฟล์นี้):** เทียบฐานข้อมูลสำหรับเก็บ logs / traces / metrics เพื่อนำไปใช้กับโปรเจกต์ Telemetry Collection Service (โฟลเดอร์ `E:\Shared\Intern\Telemetry Collection Service\prototype` อ่าน `README.md` ที่นั่นเพื่อเข้าใจระบบ: collector → Kafka → worker → ฐานข้อมูล → console + billing ตอนนี้ prototype ใช้ SQLite และเอกสาร Research เสนอ ClickHouse + PostgreSQL สำหรับระบบจริง)
- **ทำไมไม่เลือก DuckDB แม้คะแนนรวมรอบแรกจะได้ที่ 2:** DuckDB เขียนได้ทีละโปรแกรม (collector, worker, console ใช้ไฟล์ร่วมกันไม่ได้) ขยายเกินเครื่องเดียวไม่ได้ และไม่มี TTL / Kafka engine แบบ ClickHouse แต่ใช้แทน SQLite ใน prototype หรือวิเคราะห์ข้อมูลเก่าได้

### 0.3 ไฟล์สำคัญในโปรเจกต์

| ไฟล์ / โฟลเดอร์ | คืออะไร |
|---|---|
| `docs\round1\` | แผน, dataset, วิธีรัน, วิธีอ่านผลของรอบแรก (โค้ดรอบแรกอยู่ที่ git tag `round1`) |
| `HOW_TO_RUN.md` | วิธีรันรอบสอง (ผู้ใช้รันเอง) |
| `bench\` | โค้ด benchmark รอบสอง (Python): `prepare.py` ตัดขนาด + คำถามพร้อมคำตอบ, `runner.py` รอบ T1–T13 + ตรวจคำตอบ, `config.py` พารามิเตอร์, `report.py` summary และ scoreboard, `adapters\<db>_.py` โค้ดเฉพาะของแต่ละ DB |
| `run\*.ps1` | สคริปต์ PowerShell ที่ผู้ใช้รัน (`prepare_data.ps1`, `run_<db>.ps1`, `run_all.ps1`, `compare.ps1`) |
| `docker\docker-compose.yml` | DB ทุกตัว แยก profile เปิดทีละตัว (`docker\.env` = เวอร์ชัน image) |
| `results\<db>_<size>_<เวลา>\` | ผลแต่ละครั้ง: `summary.md`, `results.json`, `docker_stats.jsonl`, log ต่าง ๆ |
| `results\scoreboard_L.md` | ตารางคะแนนขนาด L (ภาษาอังกฤษ สร้างจาก `run\compare.ps1`) |
| `results\scoreboard_M_TH.docx`, `results\scoreboard_L_TH_v2.docx` | รายงานภาษาไทยของขนาด M และ L (v2 = ฉบับอ่านง่ายสำหรับคนนอก ใช้ฉบับนี้เป็นแบบ) |
| `tools\report_docx\make_scoreboard_L_TH.js` | สคริปต์ Node.js ที่สร้าง `scoreboard_L_TH_v2.docx` (ต้องมี npm package `docx` v9: `npm install docx@9` ในโฟลเดอร์ชั่วคราว แล้วรัน `node make_scoreboard_L_TH.js <ไฟล์ปลายทาง.docx>`) ตัวเลขผลเขียนไว้ในสคริปต์โดยตรง ถ้าผลเปลี่ยนต้องแก้ในสคริปต์ |
| `data\raw\rcaeval\` | dataset รอบสอง: `zip\` ไฟล์ที่โหลด, `extracted\` ไฟล์ที่แตกแล้ว |

### 0.4 สถานะ ณ วันที่ 2026-12-22

- รอบแรกครบทุกขนาด ทำรายงาน L แล้ว (`scoreboard_L_TH_v2.docx`)
- รอบสอง Phase 1 เสร็จ: RE2-SS และ RE2-OB โหลด ตรวจ md5 และแตกไฟล์แล้ว (ตรวจซ้ำบนเครื่อง Windows 2026-12-22: md5 ตรง ไฟล์ครบ) RE2-OB มี traces พร้อม `parentSpanID` → **ไม่ต้องโหลด RE2-TT**
- รอบสอง **Phase 2–4 เขียนสคริปต์เสร็จแล้ว** และทดสอบกับ DB จริงทั้ง 4 ตัวด้วยข้อมูลชุดเล็ก (ทุกคำตอบตรง ยกเว้นข้อจำกัดใน `HOW_TO_RUN.md` หัวข้อ 4)
- **งานถัดไป:** ผู้ใช้รัน `.\run\prepare_data.ps1 -Size S,M,L` แล้ว `.\run\run_all.ps1 -Size S -Quick` → M → L (Phase 5–6)
- ข้อมูลที่ดาวน์โหลดมาถือเป็นข้อมูลภายนอก: อ่านด้วย `python -I` และอย่ารันสคริปต์ใด ๆ จากในโฟลเดอร์ dataset
- RE2-OB โหลดและตรวจบน **เครื่อง Linux** (ไดรฟ์ภายนอก My Passport, path `/run/media/<user>/My Passport/Shared/Intern/find_best_db`) ไม่ใช่เครื่อง Windows เดิม ถ้าใช้ Linux ให้ใช้ `curl` / `md5sum` แทน `curl.exe` / `Get-FileHash` ในหัวข้อ 3.6

### 0.5 ข้อควรระวังเมื่อย้ายเครื่อง

- **ผลรอบแรกวัดบนเครื่อง i5-13400F / RAM 16 GB** (ดู `hardware-constraints.md`) ถ้ารันรอบสองบนเครื่องอื่น ห้ามเอาตัวเลขไปเทียบกับรอบแรกตรง ๆ และทุก DB ในรอบสองต้องรันบนเครื่องเดียวกัน
- path ในเอกสารอ้างอิงไดรฟ์ `E:\` และ `D:\` (Docker เก็บข้อมูลบน D:) เครื่องใหม่อาจต่างกัน ให้เช็กก่อน
- ต้องตั้งค่าเครื่องตาม `HOW_TO_RUN.md` หัวข้อ 0 (execution policy, `.wslconfig` memory=12GB) และย้าย Disk image ของ Docker ไปไดรฟ์ที่ว่างพอ
- `data\` ขนาดใหญ่ (dataset L และ RCAEval หลาย GB) ถ้าไม่ได้คัดลอกมาด้วย สร้างใหม่ได้: รอบแรกด้วย `run\generate_data.ps1` (seed 42) รอบสองด้วยคำสั่งโหลดในหัวข้อ 3.6

---

## 1. เป้าหมาย

หาว่าฐานข้อมูลตัวไหนเหมาะเป็นที่เก็บข้อมูลของ **Telemetry Collection Service** ซึ่งต้อง:

- รับ logs, traces, metrics ต่อเนื่องจากหลายบริษัทผ่านมาตรฐาน OpenTelemetry (OTLP)
- ให้คนค้นหา log, เปิดดู trace และดูกราฟ metrics ได้ในเวลาเดียวกับที่ข้อมูลไหลเข้า
- เก็บข้อมูลได้ประหยัด (บีบอัดดี) และลบข้อมูลเก่าตามระยะเวลาที่กำหนดได้

**ทำไมต้องทดสอบรอบใหม่:** รอบแรกใช้ข้อมูลร้านค้า (ตาราง users/products/orders) ซึ่งไม่เหมือนงาน telemetry ฐานข้อมูลส่วนใหญ่ในรอบนี้ไม่มี JOIN และไม่ได้ออกแบบให้แก้ไขทีละรายการ จึงต้องใช้ข้อมูลและรายการทดสอบชุดใหม่

---

## 2. ฐานข้อมูลที่ทดสอบ (กลุ่ม 1: ตัวเดียวเก็บได้ครบ 3 แบบ)

| DB | ทำไมเลือก | รับ OTLP อย่างไร (ต้องยืนยันตอนติดตั้ง) |
|---|---|---|
| **ClickHouse** | ตัวที่เอกสาร Research ของโปรเจกต์เสนอไว้ มี schema มาตรฐานของ OpenTelemetry รอบแรกโหลดข้อมูลจำนวนมากเร็วที่สุด | ผ่าน OpenTelemetry Collector (clickhouse exporter) |
| **GreptimeDB** | ออกแบบมาเพื่อ observability โดยตรง | รับ OTLP/HTTP ได้เอง |
| **OpenObserve** | เบา ติดตั้งง่าย มีหน้า UI ในตัว | รับ OTLP ได้เอง |
| **OpenSearch** | มาตรฐานของการค้นหา log รอบแรกชนะการกรองข้อมูล (B2) | ผ่าน OpenTelemetry Collector (opensearch exporter) หรือ Data Prepper |

**กลุ่ม 2 (ทดสอบเสริม ถ้ามีเวลา):** เทียบเป็นชุด
- ชุด Grafana: Loki + Tempo + Prometheus
- ชุด Victoria: VictoriaLogs + VictoriaMetrics + Tempo

**ตัดออก:** TimescaleDB (ค้น log ปริมาณมากไม่ใช่จุดแข็ง), Elasticsearch (ซ้ำกับ OpenSearch), Mimir / Doris / StarRocks (หนักเกินเครื่องนี้), DuckDB / SQLite (เขียนได้ทีละโปรแกรม), Qdrant / Valkey / Supabase (ไม่ตรงกับงานนี้)

---

## 3. Dataset

### 3.1 ข้อมูลหลัก: RCAEval RE2

ข้อมูลจริงจากระบบ microservice ที่รันบน Kubernetes มีโหลด 10–200 request ต่อวินาที และจำลองความผิดพลาด (CPU, หน่วยความจำ, ดิสก์, network) เก็บ metrics ด้วย Prometheus, logs ด้วย Loki และ traces ด้วย Jaeger

| รายการ | ค่า |
|---|---|
| แหล่ง | Zenodo record 14590730 (เวอร์ชัน v2, ม.ค. 2025) |
| License | **CC BY 4.0** (ตาม Zenodo) ใช้ได้ทุกวัตถุประสงค์ ต้องอ้างอิงที่มา (README บน GitHub เขียนว่า MIT ให้ยึดตาม Zenodo) |
| อ้างอิง | DOI 10.5281/zenodo.14590730 และ Pham et al., arXiv:2412.17015 |

**ไฟล์ของ RE2** (แต่ละระบบแยกไฟล์)

| ไฟล์ | ระบบ | ขนาด | md5 | สถานะ |
|---|---|---|---|---|
| RE2-SS.zip | Sock Shop (ร้านขายถุงเท้าจำลอง, 15 service) | 245.6 MB | `bd747a8fc7c5be00c613e13fbf9dd74b` | ✅ โหลดแล้ว md5 ตรง แตกไฟล์แล้ว |
| RE2-OB.zip | Online Boutique (ร้านค้าของ Google, 12 service) | 1.2 GB (1,191,025,569 bytes) | `b9e23f8842c404b396ffd2becff15de4` | ✅ โหลดแล้ว md5 ตรง แตกไฟล์แล้ว (2026-12-22) |
| RE2-TT.zip | Train Ticket (ระบบจองตั๋วรถไฟของ Fudan, 64 service) | 2.8 GB | `a7fbcd1ada406067dcc50771ae398408` | ➖ ไม่ต้องโหลด (OB มี traces พอแล้ว) |

### 3.2 ผลตรวจ RE2-SS (ตรวจแล้ว 2026-12-22)

| ชนิด | ผล |
|---|---|
| โครงสร้าง | 90 เคส (5 service × 6 ความผิดพลาด × 3 รอบ) เคสละ 24 นาที |
| **Logs** | 7,566,220 บรรทัด ข้อความเฉลี่ย 161 ตัวอักษร 15 service (front-end 53%) คอลัมน์ `time, timestamp (ns), container_name, message, level, req_path, error` |
| **Metrics** | ราว 600 series เก็บทุก 1 วินาที รวมราว 78 ล้านจุด อยู่ในรูปตารางกว้าง (1 คอลัมน์ต่อ 1 metric) ไฟล์ `metrics.csv` และ `simple_metrics.csv` |
| **Traces** | ❌ **ไม่มีไฟล์ traces.csv เลย** |
| ข้อควรระวัง | คอลัมน์ `level` ว่างทุกบรรทัด ถ้าจะกรองตามระดับ log ต้องดึงจากข้อความเอง |

ที่เก็บ: `data\raw\rcaeval\zip\RE2-SS.zip` และแตกไว้ที่ `data\raw\rcaeval\extracted\RE2-SS\` (2.2 GB)

### 3.3 ผลตรวจ RE2-OB (ตรวจแล้ว 2026-12-22)

| ชนิด | ผล |
|---|---|
| โครงสร้าง | zip มี 1,214 รายการ ไม่มี path อันตราย 30 ความผิดพลาด (5 service × cpu/delay/disk/loss/mem/socket) × 3 รอบ = 90 เคส **บวกเคสซ้อน 1 เคส** ที่ `checkoutservice_cpu/multi-source-data/` (มาพร้อม `multi-source-data.zip` 12.8 MB) รวมนับได้ 91 |
| **Logs** | 15,224,545 บรรทัด 11 service (frontend 36%, currencyservice 31%) ข้อความเฉลี่ย 38 ตัวอักษร คอลัมน์ `time, timestamp (ns), container_name, message, level, req_path, error, cluster_id, log_template` |
| **Traces** | ✅ 34,853,232 spans / 2,114,622 traces / 7 service (frontendservice 51%) คอลัมน์ `time, traceID, spanID, serviceName, methodName, operationName, startTimeMillis, startTime (µs), duration, statusCode, parentSpanID` → **มี `parentSpanID` ต่อเป็นต้นไม้ได้** |
| **Metrics** | `metrics.csv` 747 series รวม 54,988,306 จุด และ `simple_metrics.csv` 86 series รวม 9,422,944 จุด (ตารางกว้างเหมือน SS) |
| ไฟล์อื่นต่อเคส | `logts.csv`, `tracets_lat.csv`, `tracets_err.csv` (สรุปเป็นช่วงเวลา), `inject_time.txt`, `cluster_info.json`, `pod-node-*.csv` |

ตัวเลขข้างบน **นับรวมเคสซ้อน** แล้ว เมื่อตัดเคสซ้อนออก (90 เคส) spans เหลือ **34,461,235**

### 3.3.1 ข้อควรระวังและวิธีจัดการ (ตรวจละเอียดและผู้ใช้อนุมัติแล้ว 2026-12-22)

| # | ปัญหา | ที่พบเมื่อตรวจละเอียด | วิธีจัดการ (ตกลงแล้ว) |
|---|---|---|---|
| 1 | เคสซ้อน `checkoutservice_cpu/multi-source-data/` | **ซ้ำกับ `checkoutservice_cpu/1` ทุกอย่าง** (จำนวน log, ช่วงเวลา, inject time เท่ากัน, md5 ของ `traces.csv` ตรงกัน) | อ่านเฉพาะ `*/1`, `*/2`, `*/3` (90 เคส) ข้ามโฟลเดอร์นี้ |
| 2 | root span มากกว่าจำนวน trace | ส่วนใหญ่เกิดจากเคสซ้ำในข้อ 1 ตัดแล้ว 2,112,210 traces (99.9%) มี root เดียว เหลือ: 2,409 traces ไม่มี root (orphan span 17,801 ตัว parent ไม่ถูกบันทึก), 3 traces มี 2 root, 75 traces มี spanID ซ้ำ | เก็บทุก span ตามจริง (ระบบจริงก็มี trace ไม่ครบ) แต่ตอนสุ่ม trace ID ทำคำถาม T6 ให้เลือก **เฉพาะ trace ที่มี root เดียวและไม่มี spanID ซ้ำ** |
| 3 | `level` ของ log ไม่สม่ำเสมอ | ต่างกันตาม service: cartservice ว่างทั้งหมด (1.57 ล้าน), adservice / recommendationservice / emailservice ใช้ `INFO`, frontend ส่วนใหญ่ `debug` บรรทัดที่ว่างมักเป็นข้อความ error (`Traceback`, `DEADLINE_EXCEEDED`, `context deadline exceeded`) | แปลงเป็นตัวพิมพ์เล็ก → OTel severity (debug=5, info=9, warn=13, error=17, fatal=21) ค่าว่างใช้**กฎ 4 ชั้น** (แก้ 2026-12-22 ดูหัวข้อ 3.3.2) แล้วใส่ attribute `level_inferred=true` และ `level_source` = `parsed` / `continued` / `keyword` / `default` |
| 4 | `statusCode` ว่าง | ว่างเฉพาะ span `frontendservice / frontend` ทั้งหมด 1,627,778 span (HTTP span ขาเข้า ไม่มีรหัส gRPC) | ว่าง → `UNSET`, 0 → `OK`, ค่าอื่น (2, 4, 13, 14) → `ERROR` และเก็บรหัสเดิมใน attribute `rpc.grpc.status_code` |
| 5 | แต่ละเคสบันทึกคนละวัน | ช่วงเวลาไม่ต่อกัน (เช่น 15 ม.ค. กับ 21 ก.พ. 2024) | ตอนต่อเส้นเวลา เลื่อน logs / traces / metrics **ของเคสเดียวกันด้วยค่าเดียวกัน** |
| 6 | หน่วยเวลาไม่เท่ากัน | log `timestamp` = ns, span `startTime` = µs, `duration` = µs (แบบ Jaeger) | แปลงทุกอย่างเป็น ns ตาม OTLP |
| 7 | ชื่อ metric SS กับ OB ต่างกัน | คนละระบบ คนละชุด service | ใส่ attribute `system=sock-shop` / `system=online-boutique` ทุกรายการ (logs และ traces ด้วย) |

### 3.3.2 กฎเดา log level (ผู้ใช้เลือกแล้ว 2026-12-22 แทนกฎเดิมใน 3.3.1 ข้อ 3)

**ปัญหาของกฎเดิม** (เดาจากคำในข้อความอย่างเดียว ไม่ดูขอบเขตคำ): ทดสอบกับรอบ 1 ของทุกเคส พบว่า SS ถูกนับเป็น ERROR เกินจริงมาก เช่น queue-master มีบรรทัด `INFO ... I/O exception` 118k บรรทัดถูกนับเป็น ERROR, ชื่อผู้ใช้สุ่มอย่าง `WArnp...` ถูกนับเป็น WARN, บรรทัด stack trace `at ...` บางบรรทัดเป็น ERROR บางบรรทัดเป็น INFO

**กฎใหม่** (ทำตามลำดับ เจอชั้นไหนก่อนใช้ชั้นนั้น) อยู่ในฟังก์ชัน `severity()` ของ `tools/telemetry/convert_rcaeval.py`

| ชั้น | ใช้เมื่อ | ผล | `level_source` |
|---|---|---|---|
| 1 | คอลัมน์ `level` มีค่า | ใช้ตามนั้น | (ไม่ใส่) |
| 2 | ข้อความมี level ที่โปรแกรมเขียนเอง: Spring Boot (`... INFO 1 ---`), MongoDB (`"s":"W"` หรือ `... I NETWORK`), MySQL (`[Warning]`), Redis (`* / # / - / .`), logrus (`level=fatal`), RabbitMQ (`=WARNING REPORT====`) | ใช้ level นั้น | `parsed` |
| 3 | บรรทัดต่อจาก log ก่อนหน้า: บรรทัดว่าง, stack trace (`\tat ...`, `File "..."`, `Caused by:`), ชื่อ exception (`java.net.XxxException: ...`) | ใช้ level ของบรรทัดก่อนหน้าของ **service เดียวกันในไฟล์เดียวกัน** ยกเว้นชื่อ exception ที่บรรทัดก่อนหน้าไม่ใช่ WARN/ERROR → ERROR | `continued` |
| 4 | นอกนั้น | มีคำ (ตรงทั้งคำ) error / exception / traceback / failed / failure / fatal / panic / deadline exceeded, ชื่อ `XxxException`/`XxxError`, `ERR!` หรือ `err=` ที่ไม่ใช่ null/nil → ERROR; มีคำ warn / warning → WARN; ไม่งั้น INFO | `keyword` / `default` |

**ผลเทียบ (รอบ 1 ของทุกเคส แถวที่ level ว่าง):**

| ระบบ | กฎเดิม ERROR / WARN | กฎใหม่ ERROR / WARN |
|---|---|---|
| SS (2.5 ล้านแถว) | 165,128 / 47 | 59,475 / 40,555 (WARN ส่วนใหญ่คือ carts `WARN Dropped spans` + stack trace) |
| OB (0.57 ล้านแถว) | 72 / 0 | 142 / 0 (ต่างแค่ traceback ของ recommendationservice) |

ข้อจำกัด: รูปแบบในชั้น 2 ปรับให้เข้ากับ dataset นี้ ถ้าใช้ dataset อื่นต้องเพิ่มรูปแบบเอง

ที่เก็บ: `data\raw\rcaeval\zip\RE2-OB.zip` และแตกไว้ที่ `data\raw\rcaeval\extracted\RE2-OB\` (8.1 GB)

### 3.4 ข้อมูลเสริม

| Dataset | ใช้ทำอะไร | ขนาด / License |
|---|---|---|
| **RCAEval RE3** (RE3-SS 101.5 MB, RE3-OB 190.8 MB, RE3-TT 241.7 MB) | ชุดเล็กสำหรับทดสอบสคริปต์และขนาด S | logs 1.7–2.7 ล้าน, traces 4.5–4.7 ล้าน / CC BY 4.0 |
| **ClickStack sample data** | ต้นแบบหน้าตาข้อมูล OTLP จริง และทดสอบว่าทุก DB รับข้อมูลได้ถูกต้อง | 7.4 MB / ไม่ระบุ license ไม่ใช้วัดผล |
| **Loghub HDFS** (ทางเลือก) | ทดสอบค้นข้อความใน log จริงเพิ่มเติม | ราว 11 ล้านบรรทัด / ใช้ฟรีเพื่อการวิจัย |
| **telemetrygen** (ของ OpenTelemetry) | ทดสอบระบบส่งข้อมูลเท่านั้น ไม่ใช้วัดผล เพราะเนื้อหาซ้ำ ๆ | สร้างเอง |

### 3.5 ขนาดข้อมูล (ยืนยันแล้วหลังตรวจ RE2-OB)

| ระดับ | logs | spans (traces) | metric points | แหล่ง |
|---|---|---|---|---|
| S | 100,000 | 100,000 | 1,000,000 | RE3 หรือส่วนหนึ่งของ RE2 |
| M | 1,000,000 | 1,000,000 | 10,000,000 | ส่วนหนึ่งของ RE2 |
| L | 10,000,000 | 10,000,000 | 100,000,000 | logs + spans จาก RE2-OB, metrics จาก RE2-SS + RE2-OB |

> มีพอทุกชนิด: logs OB 15.2 ล้าน (SS 7.57 ล้าน), spans OB 34.9 ล้าน (SS ไม่มี), metric points OB 55 ล้าน + SS ราว 78 ล้าน ไม่ต้องใช้ RE2-TT

### 3.6 วิธีดาวน์โหลดเอง (PowerShell)

เปิด PowerShell ที่โฟลเดอร์โปรเจกต์ แล้วรันทีละคำสั่ง `-C -` ทำให้โหลดต่อจากไฟล์ที่ค้างไว้ได้ ถ้าเน็ตหลุดให้รันคำสั่งเดิมซ้ำ

```powershell
cd E:\Shared\Intern\find_best_db\data\raw\rcaeval\zip
```

```powershell
curl.exe -L -C - --retry 10 --retry-all-errors -o RE2-OB.zip "https://zenodo.org/records/14590730/files/RE2-OB.zip?download=1"
```

ตรวจ md5 (ต้องได้ `B9E23F8842C404B396FFD2BECFF15DE4`):

```powershell
Get-FileHash RE2-OB.zip -Algorithm MD5
```

ถ้าต้องการ RE2-TT (2.8 GB, md5 `A7FBCD1ADA406067DCC50771AE398408`):

```powershell
curl.exe -L -C - --retry 10 --retry-all-errors -o RE2-TT.zip "https://zenodo.org/records/14590730/files/RE2-TT.zip?download=1"
```

> โหลดเสร็จแล้วบอกได้เลย จะช่วยตรวจ md5 แตกไฟล์ (ตรวจ path ก่อนแตก) และนับข้อมูลให้

---

## 4. ภาพรวม Phase

| Phase | ชื่อ | ระยะเวลา | ผลลัพธ์ | สถานะ |
|---|---|---|---|---|
| 0 | วางแผนและเลือก DB / dataset | 1 วัน | ไฟล์นี้ | ✅ เสร็จ |
| 1 | เตรียม dataset | 1–2 วัน | RE2-OB โหลดและตรวจแล้ว รู้ว่ามี traces หรือไม่ | ✅ (เหลืองานทางเลือก) |
| 2 | แปลงข้อมูลเป็น OTLP | 2–3 วัน | สคริปต์แปลง + ข้อมูล S/M/L | ✅ สคริปต์ ⏳ รอรันข้อมูลเต็ม |
| 3 | เตรียม DB 4 ตัว | 2 วัน | `docker-compose` profile ใหม่ (ไม่ใช้ OTel Collector) | ✅ |
| 4 | สร้างรอบทดสอบ telemetry | 3–4 วัน | สคริปต์วัดผลชุดใหม่ (หัวข้อ 5) | ✅ |
| 5 | รอบทดลองขนาด S | 1 วัน | แก้บั๊ก ตรวจว่าทุก DB ตอบตรงกัน | ⬜ |
| 6 | แข่งจริงขนาด M และ L | 3–4 วัน | ผลครบทุกรอบ | ⬜ |
| 7 | วิเคราะห์และทำรายงาน | 2–3 วัน | scoreboard + รายงานภาษาไทยแบบอ่านง่าย | ⬜ |

**รวม:** ราว 3 สัปดาห์

---

## Phase 0: วางแผน ✅

- [x] สรุปผลรอบแรกขนาด L (scoreboard + รายงาน .docx)
- [x] กำหนดขอบเขต: DB ที่เก็บ logs/traces/metrics ได้ครบในตัวเดียว และรันไหวที่ 4 CPU / 8 GB
- [x] เลือก DB กลุ่ม 1: ClickHouse, GreptimeDB, OpenObserve, OpenSearch
- [x] สำรวจ dataset: Loghub, RCAEval, ClickStack, telemetrygen, TSBS, OpenSearch http_logs
- [x] ตรวจ ClickStack sample (7.4 MB เล็กเกินไป ใช้เป็นต้นแบบรูปแบบเท่านั้น)
- [x] ตรวจ license และขนาดไฟล์ RCAEval
- [x] โหลดและตรวจ RE2-SS (ไม่มี traces)

---

## Phase 1: เตรียม dataset 🟡

- [x] โหลด RE2-OB.zip (ดูคำสั่งในหัวข้อ 3.6) และตรวจ md5 (ตรง)
- [x] ตรวจรายชื่อไฟล์ใน zip ว่ามี `traces.csv` หรือไม่ และไม่มี path อันตราย แล้วค่อยแตกไฟล์ (มีครบทุกเคส ไม่มี path อันตราย)
- [x] นับจำนวน logs / spans / metric points ของ RE2-OB (หัวข้อ 3.3)
- [x] เช็กคอลัมน์ของ traces: มี `parentSpanID` ✅
- [x] ~~ถ้า RE2-OB ไม่มี traces หรือมีน้อยเกินไป → โหลด RE2-TT~~ ไม่ต้องโหลด
- [ ] (ทางเลือก) โหลด RE3-SS หรือ RE3-OB เป็นชุดทดลองขนาดเล็ก
- [ ] โหลด ClickStack sample (7.4 MB) ไว้เป็นต้นแบบรูปแบบ OTLP
- [ ] บันทึกที่มา เวอร์ชัน md5 และ license ของทุกไฟล์ลงใน dataset-telemetry.md

---

## Phase 2: แปลงข้อมูลเป็น OTLP

**เป้าหมาย:** ทุก DB ได้ข้อมูลชุดเดียวกัน ส่งเข้าด้วยวิธีเดียวกัน

> กฎการทำความสะอาดข้อมูลทั้งหมดอยู่ในหัวข้อ 3.3.1 (อนุมัติแล้ว)

**สถานะ (2026-12-22):** เขียน `tools/telemetry/convert_rcaeval.py` แล้ว ทดสอบแค่ชุดเล็กมาก (2 เคส × 300 แถวต่อไฟล์) บน notebook **ยังไม่ได้แปลงข้อมูลเต็ม** รอรันบนเครื่องทดสอบหลัก
- วิธีใช้: `python -I tools/telemetry/convert_rcaeval.py --system ss --system ob` (ผลลัพธ์อยู่ที่ `data/telemetry/converted/<system>/` ได้แก่ `logs/spans/metrics.jsonl.gz` + `manifest.json`) ถ้าใส่ `--max-cases N --max-rows N` จะลองเฉพาะส่วนเล็ก ๆ
- เส้นเวลาใหม่: เริ่ม 2026-01-05 00:00 UTC เคสละ 30 นาทีเรียงตามชื่อ จุด inject อยู่ที่นาทีที่ 12 ของทุกเคส SS กับ OB ใช้เส้นเวลาเดียวกัน (เหมือนลูกค้า 2 รายส่งข้อมูลพร้อมกัน)
- พบเพิ่ม: `metrics.csv` ของ OB `checkoutservice_cpu/2` และ `checkoutservice_mem/2` มีแถวท้ายไฟล์ที่ไม่มีเวลา รวม 514 แถว สคริปต์ข้ามแถวเหล่านี้และนับไว้ใน manifest (`metric_row_no_time`)
- ✅ ตัดสินใจแล้ว (2026-12-22): เปลี่ยนกฎเดา level เป็นกฎ 4 ชั้นในหัวข้อ 3.3.2 แก้ในสคริปต์แล้ว ทดสอบกับ 3 เคส × 3,000 แถวผ่าน

- [x] เขียนสคริปต์แปลง CSV ของ RCAEval (ยังไม่ได้รันข้อมูลเต็ม) รูปแบบ JSON lines ที่ใช้ชื่อฟิลด์ตาม OTel ตัวส่ง OTLP จะอ่านไฟล์นี้อีกที
  - อ่านเฉพาะ `*/1`, `*/2`, `*/3` ข้ามเคสซ้อนของ OB (3.3.1 ข้อ 1)
  - logs: `timestamp` (ns) → time, `container_name` → service.name, `message` → body, `level` → severity (3.3.1 ข้อ 3)
  - traces: traceID, spanID, parentSpanID, serviceName, operationName, startTime/duration (µs → ns), status (3.3.1 ข้อ 4)
  - metrics: แปลงตารางกว้าง (1 คอลัมน์ต่อ metric) เป็น gauge ทีละจุด
  - ทุกรายการใส่ attribute `system` (3.3.1 ข้อ 7)
- [x] ต่อเวลาของ 90 เคสต่อระบบ (เคสละราว 24 นาที) ให้เป็นเส้นเวลาเดียวกัน เลื่อนทุกชนิดของเคสเดียวกันด้วยค่าเดียวกัน (3.3.1 ข้อ 5)
- [x] ดึงระดับ log จากข้อความ: SS ว่างทุกบรรทัด, OB ว่างบางส่วน (กฎ 4 ชั้น หัวข้อ 3.3.2)
- [x] ตัดข้อมูลเป็นขนาด S / M / L แบบกำหนดผลได้ (fix seed) ให้ S ⊂ M ⊂ L (`bench/prepare.py`: เรียงตามเวลาแล้วเอา N แถวแรก)
- [x] สร้างชุดคำถามสำหรับทดสอบ (คำค้น, trace ID, ช่วงเวลา) และคำนวณคำตอบที่ถูกไว้ล่วงหน้า (trace ID สำหรับ T6 เลือกเฉพาะ trace ที่มี root เดียวและไม่มี spanID ซ้ำ ตาม 3.3.1 ข้อ 2)
- [x] เก็บข้อมูลที่แปลงแล้วเป็นไฟล์ JSON lines (gzip) ไฟล์ละ 200,000 แถว เพื่อให้ไม่ต้องแปลงซ้ำตอนวัดผล
- [x] จุดตัด T13 แยกตามชนิดข้อมูล ลงต้นชั่วโมงที่อยู่ในช่วงข้อมูลและใกล้กลางที่สุด (ผู้ใช้เลือก 2026-12-22)
- [ ] รันข้อมูลเต็มบนเครื่องทดสอบ (`.\run\prepare_data.ps1 -Size S,M,L`) แล้วตรวจ `manifest.json` เทียบกับหัวข้อ 3.3.2

---

## Phase 3: เตรียม DB 4 ตัว

- [x] profile ใน `docker/docker-compose.yml`: clickhouse, opensearch, greptimedb, openobserve
- [x] เพดาน 4 CPU / 6 GB (S, M) และ 4 CPU / 8 GB (L) ต่อ container รันทีละตัว (เหมือนรอบแรก)
- [x] วิธีส่งข้อมูล (ผู้ใช้ยืนยัน 2026-12-22): **ส่งตรงเข้า bulk API ของแต่ละ DB** ด้วยแถวแบบเดียวกัน ไม่ผ่าน OTel Collector
  (ClickHouse และ OpenSearch ไม่มี OTLP endpoint ในตัว) ข้อเสีย: ไม่ได้วัดเส้นทาง OTLP จริง ต้องเขียนไว้ในรายงาน
- [x] ClickHouse: MergeTree แบบ OTel exporter (ts เป็น Int64 ns + CODEC Delta/ZSTD) partition รายชั่วโมงเพื่อให้ T13 ลบทั้ง partition ได้
- [x] OpenSearch: heap 3 GB (S/M) / 4 GB (L) เหมือนรอบแรก
- [x] จดเวอร์ชัน: `docker/.env` (ClickHouse 25.8, OpenSearch 3.1.0, GreptimeDB v1.3.3, OpenObserve v1.2.0) และในผลแต่ละครั้ง

---

## Phase 4: รอบทดสอบ telemetry (ร่าง)

| รหัส | หมวด | ทดสอบอะไร | ตัวอย่างในงานจริง | วัด |
|---|---|---|---|---|
| T1 | นำเข้า | นำเข้า logs / spans / metrics จำนวนมาก (แยกชนิด) | บริษัทลูกค้าส่งข้อมูลเข้ามาปริมาณมาก | รายการต่อวินาที ⬆️ |
| T2 | นำเข้า | นำเข้าต่อเนื่อง **พร้อมกับ** มีคนค้นหา | ใช้งานจริงตลอดเวลา | อัตรานำเข้า + เวลาค้นหา p95 |
| T3 | ค้น log | กรอง log ตามช่วงเวลา + service | เปิดดู log ของ service หนึ่งในชั่วโมงที่ผ่านมา | ms ⬇️ |
| T4 | ค้น log | ค้นคำในข้อความ log (full-text) | ค้นหา "timeout" หรือ "503" | ms ⬇️ + จำนวนที่เจอถูกต้อง |
| T5 | ค้น log | นับ log error ต่อนาที | กราฟจำนวน error | ms ⬇️ |
| T6 | trace | เปิด trace จาก trace ID | คลิกดูรายละเอียด request หนึ่ง | ms ⬇️ |
| T7 | trace | หา trace ที่ช้า (duration > X) ของ service หนึ่ง | หาสาเหตุที่ระบบช้า | ms ⬇️ |
| T8 | metrics | กราฟ metric หนึ่งตัวในช่วงเวลา (ค่าเฉลี่ยต่อนาที) | dashboard CPU / หน่วยความจำ | ms ⬇️ |
| T9 | metrics | สรุป metric หลาย series พร้อมกัน | dashboard ภาพรวมทุก service | ms ⬇️ |
| T10 | ทรัพยากร | พื้นที่ดิสก์ต่อข้อมูลดิบ (อัตราบีบอัด) | ค่าพื้นที่เก็บข้อมูล | เท่า ⬆️ |
| T11 | ทรัพยากร | หน่วยความจำสูงสุด | ขนาดเครื่องที่ต้องเช่า | MB ⬇️ |
| T12 | ทรัพยากร | เวลาเปิดจนพร้อมใช้ | กู้คืนหลังรีสตาร์ต | วินาที ⬇️ |
| T13 | ดูแลระบบ | ลบข้อมูลเก่ากว่า N วัน (retention) | ลบข้อมูลตามแพ็กเกจลูกค้า | วินาที ⬇️ + พื้นที่คืน |

- [x] ยืนยันรายการทดสอบ T1–T13 (มี traces ครบ)
- [x] เขียน adapter ของแต่ละ DB (`bench/adapters/{clickhouse_,opensearch_,greptimedb_,openobserve_}.py`)
- [x] ตรวจความถูกต้อง: ทุกคำถามเทียบกับคำตอบที่คำนวณไว้ด้วย DuckDB ตอนเตรียมข้อมูล (ไม่ใช่แค่เทียบ hash ระหว่าง DB แบบรอบแรก)
- [x] ระบบเก็บผลและ scoreboard (`bench/report.py`) เปลี่ยนเป็นรอบ T1–T13 แล้ว scoreboard รอบสองชื่อ `results/scoreboard_r2_<size>.md`

---

## Phase 5–7

- [ ] **Phase 5:** รันขนาด S ทุก DB แก้บั๊ก ตรวจว่าคำตอบตรงกัน
- [ ] **Phase 6:** รันขนาด M แล้ว L ทีละ DB เก็บผลใน `results/` แบบเดิม
- [ ] **Phase 7:** ทำ scoreboard และรายงานภาษาไทยแบบอ่านง่าย (โครงเดียวกับ `scoreboard_L_TH_v2.docx`: ข้อมูลที่ทดสอบ, วิธีตรวจผลและข้อจำกัด, ผลแยกหมวด, สรุปที่ 1 ของแต่ละหมวด) และสรุปคำแนะนำสำหรับ Telemetry Collection Service

---

## 5. คำถามที่ยังเปิดอยู่

| คำถาม | ตอบได้เมื่อ |
|---|---|
| ~~RE2-OB มี traces ไหม และมี `parent_span_id` ไหม~~ | ✅ ตอบแล้ว: มีทั้งคู่ (หัวข้อ 3.3) |
| ~~ขนาด L ใช้ OB อย่างเดียวพอไหม หรือต้องใช้ TT~~ | ✅ ตอบแล้ว: ไม่ต้องใช้ TT (metrics ใช้ SS + OB) |
| ~~ส่งข้อมูลผ่าน Collector ตัวเดียวกัน หรือส่งตรงเข้าแต่ละ DB~~ | ✅ ตอบแล้ว: ส่งตรงเข้า bulk API ของแต่ละ DB (หัวข้อ Phase 3) |
| ทดสอบกลุ่ม 2 (ชุด Grafana / Victoria) ด้วยไหม | หลังกลุ่ม 1 เสร็จ ถ้ามีเวลา |
| ต้องแจ้งพี่เลี้ยงเรื่อง license ไหม | CC BY 4.0 ใช้ได้ แค่ต้องอ้างอิง (ต่างจาก Amazon ที่ไม่ระบุ license) |

---

## 6. แหล่งอ้างอิง

- RCAEval: [Zenodo v2](https://zenodo.org/records/14590730) · [GitHub](https://github.com/phamquiluan/RCAEval) · [งานวิจัย arXiv:2412.17015](https://arxiv.org/abs/2412.17015)
- ClickStack sample data: [เอกสาร](https://clickhouse.com/docs/clickstack/example-datasets/sample-data) · ไฟล์ `https://storage.googleapis.com/hyperdx/sample.tar.gz`
- Loghub: [GitHub](https://github.com/logpai/loghub) · [งานวิจัย arXiv:2008.06448](https://arxiv.org/abs/2008.06448)
- telemetrygen: [pkg.go.dev](https://pkg.go.dev/github.com/open-telemetry/opentelemetry-collector-contrib/cmd/telemetrygen)
- TSBS: [GitHub](https://github.com/timescale/tsbs)
