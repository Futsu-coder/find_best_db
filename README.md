# find_best_db — DB Battle

เอาฐานข้อมูลหลายประเภทมาแข่งกันบนเครื่องเดียวกัน (Windows + Docker) เพื่อดูว่าแต่ละตัวเด่นด้านไหน
ผู้เข้าแข่งขัน: PostgreSQL (+ Supabase REST), SQLite, DuckDB, ClickHouse, OpenSearch, Qdrant, Valkey

## สำหรับคนที่มาทำต่อ: รอบ 2 (Telemetry)

รอบ 1 (ข้อมูลร้านค้า 8 DB) **เสร็จแล้ว** ผลอยู่ใน `results/` งานที่ทำต่อคือ **รอบ 2: เทียบ DB สำหรับเก็บ logs / traces / metrics**
(ClickHouse, GreptimeDB, OpenObserve, OpenSearch) เพื่อนำผลไปใช้กับโปรเจกต์ Telemetry Collection Service

**อ่านก่อนเริ่ม:** [roadmap-telemetry.md](roadmap-telemetry.md) หัวข้อ 0 (วิธีทำงานที่ตกลงกันไว้ สถานะล่าสุด ข้อควรระวังเมื่อย้ายเครื่อง)
และหัวข้อ 3.3.1 (กฎทำความสะอาดข้อมูลที่อนุมัติแล้ว)

### สถานะ (2026-12-22)

| Phase | งาน | สถานะ |
|---|---|---|
| 0 | วางแผน เลือก DB และ dataset | ✅ |
| 1 | โหลดและตรวจ dataset RCAEval RE2-SS / RE2-OB | 🟡 เกือบเสร็จ (เหลืองานทางเลือก) |
| 2 | แปลงข้อมูลเป็นรูปแบบ OTel | ⏳ **ทำต่อตรงนี้** — สคริปต์เขียนแล้ว ยังไม่ได้แปลงข้อมูลเต็ม |
| 3–7 | เตรียม DB, เขียนรอบทดสอบ, รันจริง, ทำรายงาน | ⬜ |

### 1. เตรียม dataset (ไม่อยู่ใน git)

RCAEval RE2 ราว 12 GB ต้องโหลดเองจาก [Zenodo](https://zenodo.org/records/14590730) (`RE2-SS.zip`, `RE2-OB.zip`)
มาไว้ที่ `data/raw/rcaeval/zip/` ตรวจ md5 แล้วแตกไฟล์ไปที่ `data/raw/rcaeval/extracted/RE2-SS/` และ `.../RE2-OB/`
คำสั่งและค่า md5 อยู่ใน [roadmap-telemetry.md](roadmap-telemetry.md) หัวข้อ 3.6 (บน Linux ใช้ `curl` / `md5sum`)
ถ้าส่งต่อกันในทีม คัดลอกโฟลเดอร์ `data/raw/rcaeval/` ให้ทางฮาร์ดดิสก์จะเร็วกว่า

### 2. แปลงข้อมูล (Phase 2)

ใช้แค่ Python 3.10+ ไม่ต้องติดตั้ง package เพิ่ม

```bash
# ลองชุดเล็กก่อน
python -I tools/telemetry/convert_rcaeval.py --system ob --max-cases 1 --max-rows 300
# แปลงเต็ม → data/telemetry/converted/<system>/
python -I tools/telemetry/convert_rcaeval.py --system ss --system ob
```

### 3. งานถัดไป

- แปลงข้อมูลเต็มแล้วตรวจ `manifest.json` ว่าจำนวน log แต่ละ severity ใกล้กับตารางผลเทียบในหัวข้อ 3.3.2 ของ roadmap
  (กฎเดา log level ตัดสินใจแล้ว เป็นกฎ 4 ชั้น แถวที่เดาจะมี attribute `level_source` บอกว่าได้มาจากชั้นไหน)
- ทำ checklist ที่เหลือของ Phase 2 (ตัดขนาด S ⊂ M ⊂ L, สร้างชุดคำถามพร้อมคำตอบที่ถูก) แล้วต่อ Phase 3

> ผลรอบ 1 วัดบนเครื่อง i5-13400F / RAM 16 GB ถ้ารันรอบ 2 บนเครื่องอื่น ห้ามเอาตัวเลขไปเทียบกับรอบ 1 ตรง ๆ
> และทุก DB ในรอบ 2 ต้องรันบนเครื่องเดียวกัน

## เริ่มอ่านจากตรงไหน

| ไฟล์ | เนื้อหา |
|---|---|
| [db-battle-plan.md](db-battle-plan.md) | แผนการแข่งขัน ผู้เข้าแข่งขัน และเกณฑ์วัดผล |
| [roadmap.md](roadmap.md) · [roadmap-telemetry.md](roadmap-telemetry.md) | ลำดับงาน |
| [hardware-constraints.md](hardware-constraints.md) | ข้อจำกัดของเครื่องที่ใช้รัน |
| [dataset.md](dataset.md) | ที่มาของ dataset และขนาด S / M / L |
| [HOW_TO_RUN.md](HOW_TO_RUN.md) · [RUN_CHECKLIST.md](RUN_CHECKLIST.md) | วิธีรัน |
| [HOW_TO_READ_RESULTS.md](HOW_TO_READ_RESULTS.md) | วิธีอ่านผล |

## โครงสร้างโฟลเดอร์

```
bench/      โค้ดตัววัดผล (Python) + adapters ของแต่ละ DB
docker/     docker-compose.yml, bench.Dockerfile, .env (pin เวอร์ชัน image)
run/        สคริปต์ PowerShell สำหรับสร้าง dataset และรันแต่ละ DB
tools/      สคริปต์เสริม (สร้างรายงาน .docx, แปลงข้อมูล telemetry)
results/    ผลการรันแต่ละรอบ + scoreboard
data/       dataset (ไม่อยู่ใน git — สร้างใหม่ด้วย run/generate_data.ps1)
```

## Quick start

```powershell
.\run\generate_data.ps1 -Size S       # ลองชุดเล็กก่อน
.\run\run_all.ps1 -Size M             # รันครบทุก DB (M หรือ L; ค่าเริ่มต้นคือ L)
```

รายละเอียดการเตรียมเครื่องครั้งแรกดูที่ [HOW_TO_RUN.md](HOW_TO_RUN.md)
