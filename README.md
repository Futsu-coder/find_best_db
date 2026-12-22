# find_best_db — DB Battle

เอาฐานข้อมูลหลายประเภทมาแข่งกันบนเครื่องเดียวกัน (Windows + Docker) เพื่อดูว่าแต่ละตัวเด่นด้านไหน

- **รอบ 1 (เสร็จแล้ว):** ข้อมูลร้านค้า 8 DB (PostgreSQL, Supabase REST, SQLite, DuckDB, ClickHouse, OpenSearch, Qdrant, Valkey)
  ผลอยู่ใน `results/` และ `results/scoreboard_L_TH_v2.docx` เอกสารอยู่ใน `docs/round1/` โค้ดอยู่ที่ git tag `round1`
- **รอบ 2 (กำลังทำ):** เทียบ DB สำหรับเก็บ logs / traces / metrics — **ClickHouse, OpenSearch, GreptimeDB, OpenObserve**
  เพื่อนำผลไปใช้กับโปรเจกต์ Telemetry Collection Service

> **AI ที่มาทำต่อ:** อ่าน [AI_talk_with_AI.md](AI_talk_with_AI.md) และ [roadmap-telemetry.md](roadmap-telemetry.md) หัวข้อ 0 ก่อน

## สถานะรอบ 2 (2026-12-22)

| Phase | งาน | สถานะ |
|---|---|---|
| 0 | วางแผน เลือก DB และ dataset | ✅ |
| 1 | โหลดและตรวจ dataset RCAEval RE2-SS / RE2-OB | ✅ (md5 ตรง แตกไฟล์ครบ) |
| 2 | แปลงข้อมูล + ตัดขนาด S/M/L + คำถามพร้อมคำตอบ | ✅ สคริปต์พร้อม ⏳ รอรันข้อมูลเต็มบนเครื่องทดสอบ |
| 3–4 | เตรียม DB 4 ตัว + รอบทดสอบ T1–T13 | ✅ สคริปต์พร้อม ทดสอบกับ DB จริงด้วยข้อมูลชุดเล็กแล้ว |
| 5–6 | รัน S (ลองระบบ) → M → L | ⏳ **ทำต่อตรงนี้** |
| 7 | scoreboard + รายงานภาษาไทย (.docx) | ⬜ |

## Quick start (รอบ 2)

```powershell
.\run\prepare_data.ps1 -Size S,M,L     # แปลง RCAEval + ตัดขนาด (ครั้งแรกใช้เวลานาน)
.\run\run_all.ps1 -Size S -Quick       # ลองระบบทุก DB (ไม่นับคะแนน)
.\run\run_all.ps1 -Size M              # รันจริง แล้วตามด้วย -Size L
```

รายละเอียดทั้งหมด (การเตรียมเครื่อง ข้อมูล ผลลัพธ์ ข้อจำกัด) อยู่ใน [HOW_TO_RUN.md](HOW_TO_RUN.md)

> ผลรอบ 1 วัดบนเครื่อง i5-13400F / RAM 16 GB ถ้ารันรอบ 2 บนเครื่องอื่น ห้ามเอาตัวเลขไปเทียบกับรอบ 1 ตรง ๆ
> และทุก DB ในรอบ 2 ต้องรันบนเครื่องเดียวกัน

## เริ่มอ่านจากตรงไหน

| ไฟล์ | เนื้อหา |
|---|---|
| [HOW_TO_RUN.md](HOW_TO_RUN.md) | วิธีรันรอบ 2 |
| [roadmap-telemetry.md](roadmap-telemetry.md) | แผนรอบ 2, dataset, กฎทำความสะอาดข้อมูล, รอบ T1–T13 |
| [AI_talk_with_AI.md](AI_talk_with_AI.md) | บันทึกส่งต่องานระหว่าง AI (สถานะล่าสุด การออกแบบ ข้อควรระวัง) |
| [hardware-constraints.md](hardware-constraints.md) | ข้อจำกัดของเครื่องที่ใช้รัน |
| [docs/round1/](docs/round1/) | เอกสารรอบ 1 (แผน, dataset, วิธีรัน, วิธีอ่านผล) |

## โครงสร้างโฟลเดอร์

```
bench/      โค้ดตัววัดผล (Python): prepare.py เตรียมข้อมูล, runner.py รอบ T1-T13, report.py summary/scoreboard,
            adapters/ โค้ดเฉพาะของแต่ละ DB
tools/      telemetry/convert_rcaeval.py แปลง RCAEval, report_docx/ สร้างรายงาน .docx
docker/     docker-compose.yml, bench.Dockerfile, .env (pin เวอร์ชัน image)
run/        สคริปต์ PowerShell: prepare_data, run_<db>, run_all, compare
results/    ผลแต่ละครั้ง + scoreboard (รอบ 1: scoreboard_<size>.md, รอบ 2: scoreboard_r2_<size>.md)
data/       dataset (ไม่อยู่ใน git): raw/rcaeval/ ข้อมูลดิบ, telemetry/ ข้อมูลที่แปลงและตัดขนาดแล้ว
```
