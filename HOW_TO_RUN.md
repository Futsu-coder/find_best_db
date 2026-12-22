# วิธีรัน DB Battle รอบ 2 (Telemetry)

เทียบ DB 4 ตัวสำหรับเก็บ logs / traces / metrics: **ClickHouse, OpenSearch, GreptimeDB, OpenObserve**
ทุกอย่างรันใน Docker ฝั่งเครื่องทดสอบต้องมีแค่ Windows + PowerShell + Docker Desktop (ไม่ต้องลง Python)

> วิธีรันรอบ 1 เก็บไว้ที่ [docs/round1/HOW_TO_RUN.md](docs/round1/HOW_TO_RUN.md) (โค้ดรอบ 1 อยู่ที่ git tag `round1`)

---

## 0. เตรียมเครื่อง (ครั้งแรกครั้งเดียว)

ทำเหมือนรอบ 1 ตาม [docs/round1/HOW_TO_RUN.md](docs/round1/HOW_TO_RUN.md) หัวข้อ 0:
อนุญาตให้รันสคริปต์ PowerShell, ตั้ง `.wslconfig` (memory=12GB) และย้าย Disk image ของ Docker ไปไดรฟ์ที่ว่างพอ
(ขนาด L ใช้พื้นที่ราว 30–40 GB ระหว่างรัน)

ต้องมี dataset RCAEval RE2 ที่แตกไฟล์แล้วอยู่ที่:

```
data\raw\rcaeval\extracted\RE2-SS\   (90 เคส)
data\raw\rcaeval\extracted\RE2-OB\   (90 เคส)
```

ถ้ายังไม่มี ดูวิธีโหลดและค่า md5 ใน [roadmap-telemetry.md](roadmap-telemetry.md) หัวข้อ 3.6

image ทุกตัวถูกโหลดเองตอนรันครั้งแรก (ขนาดบนดิสก์: ClickHouse ~1.1 GB, OpenSearch ~2.6 GB, GreptimeDB ~1.1 GB, OpenObserve ~0.7 GB,
alpine ~13 MB ใช้วัดขนาดดิสก์) เวอร์ชันกำหนดไว้ใน `docker\.env`

---

## 1. เตรียมข้อมูล (คำสั่งเดียว)

```powershell
.\run\prepare_data.ps1 -Size S,M,L
```

สคริปต์ทำ 2 ขั้น:
1. **แปลงข้อมูล** (ครั้งแรกครั้งเดียว ใช้เวลานาน): CSV ของ RCAEval → `data\telemetry\converted\` (JSON lines + `manifest.json`)
2. **ตัดขนาด S / M / L** และคำนวณคำถามพร้อมคำตอบที่ถูก → `data\telemetry\<size>\`

ถ้ารันซ้ำ ขั้นที่ 1 จะข้ามไปเอง (ใส่ `-Reconvert` ถ้าต้องการแปลงใหม่)

| ขนาด | logs | spans | metric points |
|---|---|---|---|
| S | 100,000 | 100,000 | 1,000,000 |
| M | 1,000,000 | 1,000,000 | 10,000,000 |
| L | 10,000,000 | 10,000,000 | 100,000,000 |

---

## 2. รัน

### ลองระบบก่อน (แนะนำทำก่อนรันจริงทุกครั้งที่ย้ายเครื่อง)

```powershell
.\run\run_all.ps1 -Size S -Quick
```

โหมด `-Quick` รันทุกรอบแต่ทำซ้ำน้อยลง ใช้ตรวจว่าทุก DB ทำงานได้และตอบถูก **ไม่นับใน scoreboard**
ท้ายสคริปต์มีตารางสรุป ช่อง status ควรเป็น `ok` ทุกตัว ยกเว้นข้อจำกัดที่รู้อยู่แล้ว (ดูหัวข้อ 4)

### รันจริง

```powershell
.\run\run_all.ps1 -Size M
.\run\run_all.ps1 -Size L
```

หรือรันทีละ DB:

```powershell
.\run\run_clickhouse.ps1 -Size M
.\run\run_opensearch.ps1 -Size M
.\run\run_greptimedb.ps1 -Size M
.\run\run_openobserve.ps1 -Size M
```

ตัวเลือกที่ใช้บ่อย:
- `-Rounds "T3,T4"` รันเฉพาะบางรอบ (T1 ถูกเพิ่มให้เอง เพราะทุกครั้งเริ่มจาก DB ว่าง)
- `-Only "greptimedb,openobserve"` (เฉพาะ `run_all.ps1`) รันซ้ำเฉพาะบาง DB
- `-KeepData` ไม่ลบข้อมูลใน DB หลังรัน (ไว้เปิดดูเอง)

ทุก DB ในขนาดเดียวกันต้องรันบนเครื่องเดียวกัน และระหว่างรันไม่ควรใช้เครื่องทำงานหนักอย่างอื่น

### ทำ scoreboard

`run_all.ps1` ทำให้เองตอนจบ หรือสั่งเอง:

```powershell
.\run\compare.ps1 -Size M
```

ผลอยู่ที่ `results\scoreboard_r2_<size>.md` (scoreboard ของรอบ 1 ชื่อ `scoreboard_<size>.md` ไม่ถูกเขียนทับ)

---

## 3. ผลที่ได้

แต่ละครั้งได้โฟลเดอร์ `results\<db>_<size>_<เวลา>\`:

| ไฟล์ | คืออะไร |
|---|---|
| `summary.md` | สรุปผลทุกรอบ อ่านไฟล์นี้ก่อน |
| `results.json` | ตัวเลขทั้งหมด รวมคำตอบที่ไม่ตรง (`got` / `want`) |
| `progress.log`, `bench_console.log`, `db_console.log` | log ไว้ดูเมื่อมีปัญหา |
| `docker_stats.jsonl` | ตัวอย่าง RAM/CPU ทุก ~0.5 วินาที (ใช้คิด T11) |

| รอบ | วัดอะไร | ทิศทาง |
|---|---|---|
| T1 Bulk Ingest | ส่งไฟล์ logs → spans → metrics ด้วย 4 worker พร้อมกัน | แถว/วินาที ⬆️ |
| T2 Ingest + Search | ส่ง logs 20% แรกซ้ำ ขณะที่อีก 2 thread ค้นแบบ T3 | p95 ของการค้น ⬇️ |
| T3 Log filter | log 100 แถวล่าสุดของ service หนึ่งในช่วง 10 นาที | ms ⬇️ |
| T4 Full-text | นับ log ที่มีคำนั้น (ตรงทั้งคำ ไม่สนตัวพิมพ์) | ms ⬇️ + accuracy |
| T5 Errors/min | นับ error (severity ≥ 17) ต่อนาที | ms ⬇️ |
| T6 Trace by ID | เปิด trace ทีละอัน 200 อัน | ms p50 ⬇️ |
| T7 Slow spans | span ที่ช้าที่สุด 100 อันของ service หนึ่ง (ช้ากว่า p99) | ms ⬇️ |
| T8 Metric graph | ค่าเฉลี่ยต่อนาทีของ metric หนึ่งตัวในช่วง 30 นาที | ms ⬇️ |
| T9 Metric overview | avg / max ของทุก series ของระบบหนึ่งในช่วง 30 นาที | ms ⬇️ |
| T10 Storage | ขนาด JSON ดิบ ÷ ขนาดบนดิสก์ | เท่า ⬆️ |
| T11 Peak memory | RAM สูงสุดของ container DB | MB ⬇️ |
| T12 Cold start | เปิด container จนตอบได้ | วินาที ⬇️ |
| T13 Retention | ลบข้อมูลเก่ากว่าจุดตัด จนจำนวนแถวที่เหลือถูกต้อง | วินาที ⬇️ |

ทุกคำถามตรวจกับคำตอบที่ถูกซึ่งคำนวณไว้ตอนเตรียมข้อมูล ถ้าไม่ตรงจะมี ❌ ใน summary และไม่ได้คะแนนในรอบนั้น
(ยกเว้น T4 ที่รายงานเป็น accuracy เพราะแต่ละ DB ตัดคำไม่เหมือนกัน)

---

## 4. ข้อจำกัดที่รู้อยู่แล้ว (ไม่ใช่บั๊ก)

| เรื่อง | รายละเอียด |
|---|---|
| OpenObserve T13 ขนาด S | OpenObserve ลบได้ทีละชั่วโมงเต็มเท่านั้น ข้อมูลขนาด S ไม่ข้ามชั่วโมง จุดตัดจึงไม่ลงต้นชั่วโมง → T13 ขึ้น error พร้อมข้อความอธิบาย (M และ L ใช้ได้) |
| OpenObserve T10 / T13 | ข้อมูลใหม่อยู่ใน WAL ก่อน แล้วค่อยเขียนเป็นไฟล์ parquet (ตั้งไว้ทุก 60 วินาที) สคริปต์รอให้เขียนครบก่อนวัด T10 และก่อน T13 (ไม่นับเวลา) จึงมีช่วงรอราว 1–2 นาที |
| GreptimeDB T13 ⚠️ | ตาราง append-only ใช้ DELETE ไม่ได้ จึงใช้ TTL + สั่ง flush/compact แทน (เป็นวิธีที่ GreptimeDB แนะนำ) |
| OpenObserve T13 ⚠️ | ลบแบบ async ทีละชั่วโมง เวลาที่วัดคือจนกว่าจำนวนแถวจะถูกต้อง |
| OpenObserve เก็บทุกชนิดเป็น log stream | เพื่อให้ทุก DB ได้ข้อมูลแถวแบบเดียวกัน (trace/metric stream ของมันต้องใช้รูปแบบ OTLP) ต้องระบุในรายงาน |
| ไม่ผ่าน OTel Collector | ทุก DB รับข้อมูลทาง bulk API ของตัวเองโดยตรง เพื่อวัดเฉพาะตัว DB |

---

## 5. เจอปัญหา

| อาการ | ทำอย่างไร |
|---|---|
| `Dataset S not found` | รัน `.\run\prepare_data.ps1 -Size S` ก่อน |
| `Not found: data\raw\rcaeval\extracted\RE2-SS` | ยังไม่ได้แตกไฟล์ RCAEval (หัวข้อ 0) |
| รอบใดขึ้น `error` | ดูข้อความในตาราง Errors ท้าย `summary.md` และ `bench_console.log` |
| คำตอบไม่ตรง (❌) | ดูรายการ "Answers that did not match" ใน `summary.md` |
| Docker ค้าง / RAM เต็ม | ปิดโปรแกรมอื่น เช็ก `.wslconfig` แล้วรันเฉพาะ DB นั้นใหม่ด้วย `-Only` |
