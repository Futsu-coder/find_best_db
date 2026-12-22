# ลำดับคำสั่งรันจริง (ฉบับสั้น)

> ทุกอย่างเตรียมไว้แล้ว: ข้อมูล S และ M สร้างเสร็จ, ทดสอบที่ขนาด S ผ่าน เหลือแค่ขั้น 3–5
> รันทุกคำสั่งจากโฟลเดอร์ `E:\Shared\Intern\find_best_db` ใน PowerShell และเปิด Docker Desktop ไว้
> วิธีอ่านผล: [HOW_TO_READ_RESULTS.md](HOW_TO_READ_RESULTS.md) | รายละเอียดเต็ม: [HOW_TO_RUN.md](HOW_TO_RUN.md)

---

## ✅ ขั้น 1–2 ทำเสร็จแล้ว (2026-12-20)

- สร้างข้อมูล S ใน Docker ด้วย embedding จริง: ผ่าน และได้ข้อมูลตรงกับที่ทดสอบบนเครื่องทุกค่า (รันซ้ำได้ผลเดิม)
- รัน SQLite และ Postgres ที่ขนาด S (ไม่ใช่ quick): ไม่มี error, hash B2/B3/B4 ตรงกัน, ใช้เวลาตัวละ ~2 นาที ผลอยู่ใน `results\sqlite_S_*` และ `results\postgres_S_*`
- สร้างข้อมูล M แล้วที่ `data\M\` (users 100k, products 10k จาก Amazon, orders 1M) ใช้เวลา ~2.5 นาที

**ประมาณเวลาขนาด M:** DB ละ ~10–20 นาที (D2 รัน 5 นาทีเต็ม) OpenSearch นานสุด รวมทั้ง 8 ตัวราว 2–3 ชั่วโมง

> **เริ่มจากขั้น 3 ได้เลย**

---

## ขั้น 3: Baseline (ทุกครั้งที่เริ่มวันใหม่ หรือหลังรีสตาร์ทเครื่อง)

```powershell
.\run\run_baseline.ps1 -Size M
```

---

## ขั้น 4: แข่งจริง ทีละตัว ตามลำดับ (DB ละ ~10–30 นาที)

ระหว่างรันไม่ควรเปิดโปรแกรมหนัก ๆ อื่น รันจบตัวหนึ่งแล้วค่อยรันตัวถัดไป

```powershell
.\run\run_sqlite.ps1 -Size M
```

```powershell
.\run\run_duckdb.ps1 -Size M
```

```powershell
.\run\run_postgres.ps1 -Size M
```

```powershell
.\run\run_supabase_rest.ps1 -Size M
```

```powershell
.\run\run_clickhouse.ps1 -Size M
```

```powershell
.\run\run_valkey.ps1 -Size M
```

```powershell
.\run\run_qdrant.ps1 -Size M
```

```powershell
.\run\run_opensearch.ps1 -Size M
```

หลังแต่ละตัว: เปิด `results\<db>_M_<เวลา>\summary.md` ดูว่าไม่มี `error` / `skipped` ถ้ามีหมวดไหน error ให้รันซ้ำเฉพาะหมวดนั้น เช่น `.\run\run_clickhouse.ps1 -Size M -Rounds B3` (สคริปต์จะรัน A1 โหลดข้อมูลให้ก่อนเสมอ เพราะทุกรอบเริ่มจาก DB ว่าง ผล A1 ใหม่จะแทนผล A1 เดิมใน scoreboard)

---

## ขั้น 5: ทำ scoreboard

```powershell
.\run\compare.ps1 -Size M
```

แล้วส่ง `results\scoreboard_M.md` (และ summary.md ของตัวที่น่าสงสัย) มาให้ฉันวิเคราะห์ จากนั้นสำรองโฟลเดอร์ `results\` ไว้

---

## รายการแยก: ขนาด L (เพดาน 8 GB)

ขนาด L (users 1M, products 100k จาก Amazon, orders 10M) เป็นการแข่งอีกรายการ มี scoreboard ของตัวเอง (`results\scoreboard_L.md`)

- สคริปต์ตั้งเพดาน **4 CPU / 8 GB ต่อ container** ให้เองเมื่อใส่ `-Size L` และจะขึ้นข้อความ `>> Size L profile` ตอนเริ่ม ไม่ต้องตั้งอะไรเพิ่ม ส่วน S/M ยังใช้ 6 GB เหมือนเดิม
- ห้ามเอาตัวเลข L ไปหารกับ M ตรงๆ ดูเหตุผลใน [HOW_TO_READ_RESULTS.md](HOW_TO_READ_RESULTS.md) ข้อ 5
- **ก่อนเริ่ม:** ปิดโปรแกรมอื่นให้มากที่สุด (เบราว์เซอร์, IDE) เพราะ DB กับตัวทดสอบอาจใช้แรมรวมเกือบ 12 GB ที่ให้ WSL ไว้
- **ประมาณเวลา:** สร้างข้อมูล ~25–30 นาที แล้ว DB ละ ~20–40 นาที รวมทั้ง 8 ตัวราว 3–4 ชั่วโมง แบ่งรันหลายวันได้ เพราะ scoreboard ใช้ผลล่าสุดของแต่ละตัว

### ทางลัด: คำสั่งเดียวรันครบ (แนะนำ)

สคริปต์ `run_all.ps1` ทำขั้น L-1 ถึง L-4 ให้ทั้งหมดตามลำดับ: สร้างข้อมูล L (ถ้ายังไม่มี) → baseline → DB ทั้ง 8 ตัว → scoreboard ถ้าตัวไหนล้ม ตัวที่เหลือยังรันต่อ จบแล้วจะขึ้นตารางสรุปว่าแต่ละตัว ok หรือไม่ ใช้กี่นาที และทุกอย่างบนจอถูกบันทึกไว้ที่ `results\run_all_L_<เวลา>.log`

ดูก่อนว่าจะรันอะไรบ้าง (ไม่รันจริง):

```powershell
.\run\run_all.ps1 -DryRun
```

รันจริง:

```powershell
.\run\run_all.ps1
```

ถ้ามีบางตัวไม่ ok ตารางท้ายสุดจะบอกคำสั่งรันซ้ำเฉพาะตัวนั้นให้ เช่น

```powershell
.\run\run_all.ps1 -SkipBaseline -Only "clickhouse,valkey"
```

ถ้าเวลาไม่พอ ใส่ `-Rounds "A1,B2,B3,B4,C2,E1"` ได้ (ทุกตัวจะรันหมวดเดียวกัน) ถ้าอยากรันทีละคำสั่งเอง ใช้ขั้น L-1 ถึง L-4 ด้านล่างแทน

### L-1: สร้างข้อมูล (ครั้งเดียว)

```powershell
.\run\generate_data.ps1 -Size L -AmazonFile data\raw\meta_Musical_Instruments.jsonl
```

### L-2: Baseline (ทุกวันที่รัน ใช้ขนาด M เหมือนเดิม เพราะเป็นแค่การเช็กความเร็วเครื่อง)

```powershell
.\run\run_baseline.ps1 -Size M
```

### L-3: แข่งทีละตัว

```powershell
.\run\run_sqlite.ps1 -Size L
```

```powershell
.\run\run_duckdb.ps1 -Size L
```

```powershell
.\run\run_postgres.ps1 -Size L
```

```powershell
.\run\run_supabase_rest.ps1 -Size L
```

```powershell
.\run\run_clickhouse.ps1 -Size L
```

```powershell
.\run\run_valkey.ps1 -Size L
```

```powershell
.\run\run_qdrant.ps1 -Size L
```

```powershell
.\run\run_opensearch.ps1 -Size L
```

ถ้าเวลาไม่พอ ให้รันเฉพาะหมวดที่ขนาดข้อมูลมีผลชัด กับ**ทุกตัว**เหมือนกัน เช่น `.\run\run_postgres.ps1 -Size L -Rounds "A1,B2,B3,B4,C2,E1"`

ถ้า DB ตัวไหนล้มเพราะแรมไม่พอ (summary มี `error` ที่ A1 หรือ bench_console.log มีคำว่า killed / OOM) ให้บันทึกเป็นผลการวิจัย และส่งผลมาให้ฉันดู อย่าเพิ่มเพดานให้ตัวนั้นตัวเดียว

### L-4: ทำ scoreboard

```powershell
.\run\compare.ps1 -Size L
```

ด้านบนของ `results\scoreboard_L.md` ต้องเขียนว่า `Resource limits: 4 CPU / 8 GB per container (size L profile)` บรรทัดเดียว ถ้ามีคำเตือนว่าใช้เพดานต่างกัน แปลว่ามีบางตัวรันด้วยเพดานผิด ให้รันตัวนั้นใหม่

> ถ้าใส่หลายหมวดใน `-Rounds` ต้องมีเครื่องหมายคำพูด `"..."` เสมอ ถ้าไม่ใส่ PowerShell จะเปลี่ยนจุลภาคเป็นช่องว่าง แล้วสคริปต์จะอ่านชื่อหมวดผิด
