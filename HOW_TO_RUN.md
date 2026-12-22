# วิธีรัน DB Battle

> ส่วนหนึ่งของ [db-battle-plan.md](db-battle-plan.md) · ลำดับงานดูที่ [roadmap.md](roadmap.md)

ทุกคำสั่งพิมพ์ใน **PowerShell** โดยให้อยู่ที่โฟลเดอร์ `E:\Shared\Intern\find_best_db`

---

## 0. เตรียมครั้งแรก (ทำครั้งเดียว)

**1) อนุญาตให้รันสคริปต์ .ps1** (เครื่องนี้ยังไม่ได้ตั้ง execution policy)

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

**2) ให้ Docker ใช้ RAM ได้พอ** เพราะต้องรัน DB (6 GB) พร้อมกับตัววัดผล (bench) โดยสร้างไฟล์ `C:\Users\User\.wslconfig` ใส่เนื้อหานี้

```ini
[wsl2]
memory=12GB
processors=12
```

จากนั้นรัน `wsl --shutdown` แล้วเปิด Docker Desktop ใหม่

**3) ย้าย Disk image location ของ Docker ไปไว้ที่ D:** โดยเข้า Docker Desktop → Settings → Resources → Advanced (ดูเหตุผลใน [hardware-constraints.md](hardware-constraints.md))

**4) เปิด Docker Desktop** ทุกครั้งก่อนรัน

> ครั้งแรกที่รันสคริปต์ใดก็ตาม ระบบจะ build image ของตัววัดผล (`dbbench-runner`) ใช้เวลาหลายนาที และจะดาวน์โหลด image ของแต่ละ DB ตอนรัน DB นั้นครั้งแรก

---

## 1. สร้าง Dataset

```powershell
.\run\generate_data.ps1 -Size S
```

- ข้อมูลจะถูกสร้างไว้ที่ `data\S\` (มี users, products, orders, queries.json, meta.json)
- ครั้งแรกจะดาวน์โหลดโมเดล embedding (`all-MiniLM-L6-v2`, ประมาณ 90 MB)
- **ใช้ข้อความสินค้าจริงจาก Amazon Reviews 2023:** ดาวน์โหลดไฟล์ `meta_<หมวด>.jsonl` มาไว้ใน `data\raw\` ก่อน แล้วรัน

```powershell
.\run\generate_data.ps1 -Size M -AmazonFile data\raw\meta_All_Beauty.jsonl
```

- **ทดสอบโค้ดเร็ว ๆ (ไม่ใช่ผลจริง):** เพิ่ม `-FakeEmbeddings` จะข้ามการคำนวณ embedding

---

## 1.5 ทดสอบระบบให้ครบทุก DB ก่อนรันจริง (ทำครั้งแรกครั้งเดียว)

ใช้สวิตช์ `-Quick` ซึ่งแต่ละรอบจะรันแค่สั้น ๆ (DB ละราว 1–3 นาที ไม่นับเวลาดาวน์โหลด image ครั้งแรก) เพื่อดูว่าทุก DB เชื่อมต่อได้และไม่มี error **ผลจากโหมดนี้ไม่ถูกนับใน scoreboard**

```powershell
.\run\generate_data.ps1 -Size S -FakeEmbeddings
.\run\run_postgres.ps1 -Size S -Quick
```

ทำแบบเดียวกันกับทุก DB ถ้าตัวไหนมี error ให้ส่ง `summary.md` กับ `db_console.log` ของตัวนั้นให้ Claude ดู พอทุกตัวผ่านแล้ว ให้สร้าง dataset ใหม่แบบไม่ใส่ `-FakeEmbeddings` ก่อนรันจริง

---

## 2. เช็กเครื่องก่อนเริ่มงานทุกวัน (baseline)

```powershell
.\run\run_baseline.ps1 -Size S
```

จะรัน SQLite รอบ B1 แล้วแสดงประวัติผลเดิม ถ้าผลต่างจากเดิมเกิน ~5–10% แปลว่าเครื่องวันนั้นผิดปกติ ให้หาสาเหตุก่อนรันต่อ

---

## 3. รันทีละ DB (ทุกหมวด)

| ลำดับ | คำสั่ง |
|---|---|
| 1 | `.\run\run_sqlite.ps1 -Size S` |
| 2 | `.\run\run_duckdb.ps1 -Size S` |
| 3 | `.\run\run_postgres.ps1 -Size S` |
| 4 | `.\run\run_supabase_rest.ps1 -Size S` |
| 5 | `.\run\run_clickhouse.ps1 -Size S` |
| 6 | `.\run\run_valkey.ps1 -Size S` |
| 7 | `.\run\run_qdrant.ps1 -Size S` |
| 8 | `.\run\run_opensearch.ps1 -Size S` |

**ตัวเลือกเพิ่มเติม:**
- `-Size M` หรือ `-Size L`: เปลี่ยนขนาดข้อมูล (ต้องสร้าง dataset ขนาดนั้นก่อน)
- `-Rounds "B1,B3"`: รันแค่บางรอบ เช่น รันซ้ำรอบที่ error
- `-KeepData`: ไม่ลบข้อมูลของ DB หลังรันเสร็จ (ปกติจะลบเพื่อประหยัดพื้นที่)

**สิ่งที่สคริปต์ทำให้อัตโนมัติ:** ล้างข้อมูลเก่า → เปิด DB → วัดเวลาเริ่มทำงาน (E3) → รันทุกรอบตามลำดับเดียวกันทุก DB → เก็บ CPU/RAM ตลอดการรัน (E2) → วัดขนาด disk (E1) → ปิด DB และลบข้อมูล → แสดงผลสรุป

ลำดับรอบภายในแต่ละ DB: `E3 → A1 → E1 → B1–B4 → C1–C2 → A2–A3 → D1–D2` (อ่านก่อนเขียน ทุก DB จะได้อ่านข้อมูลชุดเดียวกัน)

---

## 4. ไฟล์ผลลัพธ์

แต่ละครั้งที่รันจะได้โฟลเดอร์ `results\<db>_<size>_<วันเวลา>\`

| ไฟล์ | เนื้อหา |
|---|---|
| **`summary.md`** | **สรุปสั้นของทุกรอบ (ไฟล์นี้ไฟล์เดียวพอสำหรับส่งให้ Claude อ่าน)** |
| `results.json` | ผลละเอียดทุกตัวเลข |
| `docker_stats.jsonl` | CPU/RAM ที่เก็บระหว่างรัน |
| `progress.log` | log ความคืบหน้า |
| `bench_console.log`, `db_console.log` | log เต็มของตัววัดผลและของ DB (ใช้ตอนหาสาเหตุ error) |

ในส่วน "Result check" ของ `summary.md` จะมี hash ของผล query รอบ B2–B4 ถ้า hash ตรงกันทุก DB แปลว่าได้คำตอบเดียวกัน ถ้าไม่ตรง แปลว่ามีตัวไหนคำนวณต่างจากตัวอื่น

---

## 5. สรุปตารางคะแนนรวม

```powershell
.\run\compare.ps1 -Size S
```

จะได้ไฟล์ `results\scoreboard_S.md` ที่จัดอันดับทุก DB ในแต่ละรอบ โดยใช้ผลล่าสุดของแต่ละรอบ

---

## แก้ปัญหาที่พบบ่อย

| อาการ | วิธีแก้ |
|---|---|
| `Docker is not running` | เปิด Docker Desktop แล้วรอจนขึ้นว่า running |
| ดาวน์โหลด image ไม่ได้เพราะไม่มี tag นี้ | แก้เวอร์ชันใน `docker\.env` แล้วรันใหม่ |
| OpenSearch ไม่ยอมเริ่ม (`max virtual memory areas`) | รัน `wsl -d docker-desktop sysctl -w vm.max_map_count=262144` |
| DB ถูกปิดกลางคัน (exit code 137) | RAM ไม่พอ ให้เช็ก `.wslconfig` และปิดโปรแกรมอื่น |
| รอบไหน error | ดูข้อความในส่วน Errors ของ `summary.md` และดู `db_console.log` แล้วรันซ้ำเฉพาะรอบนั้นด้วย `-Rounds` |
| ไดรฟ์ C: เต็ม | ย้าย Disk image location ของ Docker ไปไว้ที่ D: แล้วรัน `docker system prune` |

---

## โครงสร้างไฟล์

```
find_best_db/
├── run/           ← สคริปต์ที่พิมพ์รันเอง (run_<db>.ps1, generate_data.ps1, compare.ps1, run_baseline.ps1)
├── bench/         ← โค้ด Python ของตัววัดผล (adapters/ = ตัวเชื่อมต่อ DB แต่ละตัว)
├── docker/        ← docker-compose.yml, .env (เวอร์ชันของ DB), bench.Dockerfile
├── data/          ← dataset (S/M/L) และไฟล์ดิบใน data/raw/
└── results/       ← ผลการรันแต่ละครั้ง + scoreboard
```
