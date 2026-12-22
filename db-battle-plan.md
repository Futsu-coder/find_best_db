# DB Battle: แผนการแข่งขันฐานข้อมูล (Research Plan)

> **เป้าหมาย:** นำฐานข้อมูลที่ได้รับความนิยมหรือถูกพูดถึงในช่วง 6 เดือนที่ผ่านมา (ก.ค.–ธ.ค. 2026) มาแข่งกันหลายรอบบนเครื่องเดียวกัน เพื่อดูว่าแต่ละตัวเด่นด้านไหน
> **สภาพแวดล้อม:** Windows + Docker (รันบนเครื่องนี้)
> **อัปเดตล่าสุด:** 2026-12-20
> **ไฟล์ที่เกี่ยวข้อง:** [roadmap.md](roadmap.md) · [hardware-constraints.md](hardware-constraints.md) · [dataset.md](dataset.md)

---

## 1. ผู้เข้าแข่งขัน (Contenders)

เลือกให้ครอบคลุมหลายประเภท ไม่ใช่เลือกแค่ตัวที่ดังที่สุด เพราะเป้าหมายคือหาว่าแต่ละตัว "เด่นด้านไหน"

| # | ฐานข้อมูล | ประเภท | ทำไมถึงเลือก (กระแสช่วงนี้) | รันแบบ |
|---|---|---|---|---|
| 1 | **PostgreSQL** (ผ่าน **Supabase** self-hosted) | Relational / OLTP | Postgres เป็น DB ที่นักพัฒนาใช้มากที่สุด และใน DB-Engines เดือน พ.ย. 2026 ไต่ขึ้นมาห่างอันดับ 3 แค่ 3.84 คะแนน ส่วน Supabase เป็นแพลตฟอร์มที่ครอบ Postgres ซึ่งกำลังมาแรง | Docker |
| 2 | **SQLite** | Embedded relational | เริ่มถูกใช้เป็น DB หลักของเว็บ production จริง ไม่ได้จำกัดอยู่แค่แอปมือถือแล้ว เป็นตัวตั้งต้น (baseline) ที่ดี | ไลบรารีในโค้ด |
| 3 | **DuckDB** | Embedded OLAP (columnar) | ครบ 40k GitHub stars ในเดือน ส.ค. 2026, ออก v1.5 และกำลังทำ v2.0 ถือว่าเป็น "SQLite ของงานวิเคราะห์" | ไลบรารีในโค้ด |
| 4 | **ClickHouse** | Server OLAP (columnar) | ตัวท็อปของ ClickBench ใช้กันมากในงาน log/analytics | Docker |
| 5 | **OpenSearch** | Search & analytics engine | เป็นมาตรฐานของงาน full-text search และ log search แบบ open source | Docker |
| 6 | **Qdrant** | Vector database | หมวด vector DB โตเร็วที่สุดเพราะงาน AI/RAG โดย Qdrant ออก v1.17 และมียอดดาวน์โหลดเกิน 250 ล้านครั้ง | Docker |
| 7 | **Valkey** | Key-value / in-memory | fork ของ Redis ที่เป็น open source เต็มตัว มีการเติบโตแรงในหลาย ranking | Docker |

### ตัวสำรอง (ใส่เพิ่มได้ถ้ามีเวลา)

| ฐานข้อมูล | เหตุผล | ข้อควรระวัง |
|---|---|---|
| **Turso (libSQL)** | SQLite ที่เขียนใหม่ด้วย Rust ให้รองรับการเขียนพร้อมกัน | เวอร์ชัน Rust ยังเป็น beta อยู่ |
| **PGlite** | Postgres ที่รันใน Node.js หรือ browser ได้ | ยังเป็นเวอร์ชัน 0.x |
| **MongoDB** | Document DB ยอดนิยม | ไม่ได้เป็นกระแสใหม่ |

> **หมายเหตุเรื่อง Supabase:** Supabase ตัวจริงคือ Postgres + API layer (PostgREST) จึงควรวัดแยก 2 ทาง
> - **Supabase (Postgres direct):** ต่อตรงเข้า Postgres เพื่อวัดความเร็วของตัว DB
> - **Supabase (REST API):** ยิงผ่าน API แบบที่แอปจริงใช้ เพื่อดูว่า overhead ของ API มีมากแค่ไหน

---

## 2. รอบการแข่งขัน (Rounds)

ไม่ใช่ทุกตัวจะลงแข่งทุกรอบ ถ้า DB ตัวไหนไม่ได้ออกแบบมาเพื่องานนั้น (เช่น Valkey กับ JOIN) จะไม่ลงรอบนั้น และนับเป็น **"ไม่รองรับ"** ซึ่งก็ถือเป็นผลการวิจัยเหมือนกัน

สัญลักษณ์: ✅ = ลงแข่ง, ⚠️ = ลงได้แต่ไม่ใช่งานถนัด / ต้องใช้ extension, ❌ = ไม่ลง

### หมวด A: การเขียน (Write)

| รอบ | วัดอะไร | ตัววัด (metric) | PG/Supabase | SQLite | DuckDB | ClickHouse | OpenSearch | Qdrant | Valkey |
|---|---|---|---|---|---|---|---|---|---|
| **A1. Bulk Insert** | โหลดข้อมูลก้อนใหญ่ครั้งเดียว (1M / 10M แถว) | rows/sec, เวลารวม | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ | ⚠️ |
| **A2. Single Insert** | insert ทีละแถว ทีละ transaction | ops/sec, latency p50/p95 | ✅ | ✅ | ⚠️ | ⚠️ | ⚠️ | ⚠️ | ✅ |
| **A3. Update / Delete** | แก้ไขและลบทีละแถว | ops/sec, latency | ✅ | ✅ | ⚠️ | ⚠️ | ⚠️ | ⚠️ | ✅ |

### หมวด B: การอ่าน (Read)

| รอบ | วัดอะไร | ตัววัด | PG/Supabase | SQLite | DuckDB | ClickHouse | OpenSearch | Qdrant | Valkey |
|---|---|---|---|---|---|---|---|---|---|
| **B1. Point Lookup** | ดึงข้อมูล 1 แถวด้วย key (`WHERE id = ?`) | ops/sec, latency p50/p95/p99 | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ | ✅ |
| **B2. Range / Filter** | กรองตามเงื่อนไข (`WHERE date BETWEEN ... AND status = ...`) | เวลาต่อ query | ✅ | ✅ | ✅ | ✅ | ✅ | ⚠️ | ❌ |
| **B3. Aggregation** | สรุปข้อมูลก้อนใหญ่ (`GROUP BY`, `SUM`, `COUNT DISTINCT`) | เวลาต่อ query | ✅ | ✅ | ✅ | ✅ | ⚠️ | ❌ | ❌ |
| **B4. JOIN** | เชื่อม 2–3 ตาราง | เวลาต่อ query | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ |

### หมวด C: การค้นหาเฉพาะทาง (Specialized Search)

| รอบ | วัดอะไร | ตัววัด | PG/Supabase | SQLite | DuckDB | ClickHouse | OpenSearch | Qdrant | Valkey |
|---|---|---|---|---|---|---|---|---|---|
| **C1. Full-text Search** | ค้นหาคำในข้อความยาว พร้อมจัดอันดับความเกี่ยวข้อง | เวลาต่อ query, ความแม่นยำของผล | ⚠️ (tsvector) | ⚠️ (FTS5) | ⚠️ (fts ext) | ⚠️ | ✅ | ⚠️ | ⚠️ (Valkey Search) |
| **C2. Vector Search** | หาข้อมูลที่คล้ายกันจาก embedding (แบบที่ใช้ในงาน AI) | QPS, latency, recall@10 | ⚠️ (pgvector) | ⚠️ (sqlite-vec) | ⚠️ (vss ext) | ⚠️ | ✅ (k-NN) | ✅ | ⚠️ |

### หมวด D: ภายใต้แรงกดดัน (Under Load)

| รอบ | วัดอะไร | ตัววัด | ผู้เข้าแข่ง |
|---|---|---|---|
| **D1. Concurrency** | ผู้ใช้พร้อมกัน 1 / 10 / 50 / 100 connections ทั้งอ่านและเขียนผสมกัน | throughput, latency p95, error rate | ทุกตัว (ตัว embedded วัดแบบหลาย thread) |
| **D2. Mixed Workload** | อ่าน 80% / เขียน 20% ต่อเนื่อง 5 นาที | ops/sec, ความนิ่งของ latency | ทุกตัวที่ผ่านหมวด A และ B |

### หมวด E: ทรัพยากรและการใช้งาน (Resources & DX)

| รอบ | วัดอะไร | ตัววัด | ผู้เข้าแข่ง |
|---|---|---|---|
| **E1. Storage Footprint** | ข้อมูลชุดเดียวกันใช้ disk เท่าไหร่ (ดูการบีบอัด) | MB/GB บน disk | ทุกตัว |
| **E2. Memory Usage** | ใช้ RAM เท่าไหร่ตอนว่าง และตอนรับโหลด | MB (idle / peak) | ทุกตัว |
| **E3. Cold Start** | ตั้งแต่สั่ง start จนพร้อมรับ query ใช้เวลาเท่าไหร่ | วินาที | ทุกตัว |
| **E4. Developer Experience** | ติดตั้งยากไหม, เอกสารดีไหม, เขียน query ง่ายไหม | คะแนน 1–5 (ให้คะแนนเองตามเกณฑ์ที่ตั้งไว้ก่อน) | ทุกตัว |

---

## 3. ข้อมูลที่ใช้แข่ง (Dataset)

📄 **รายละเอียดอยู่ใน [dataset.md](dataset.md)**

สรุปสั้น ๆ: ใช้โจทย์ระบบ e-commerce สมมติ (`users`, `products`, `orders`) มี 3 ขนาด (S / M / L) โดย
- `users`, `orders` **สร้างเอง** ด้วยสคริปต์ที่ fix seed
- `products` ใช้ **ข้อความจริงจาก Amazon Reviews 2023** และคำนวณ embedding เองบนเครื่อง

---

## 4. กติกาความยุติธรรม (Fairness Rules)

1. **ทรัพยากรเท่ากัน:** จำกัดทุก container เท่ากันที่ `--cpus=4 --memory=6g` (ตามข้อจำกัดใน [hardware-constraints.md](hardware-constraints.md)) และรัน SQLite/DuckDB ใน container ที่จำกัดเท่ากันด้วย
2. **เครื่องเดียวกัน และไม่เปิดโปรแกรมอื่นหนัก ๆ** ระหว่างวัด
3. **Windows + Docker:** ให้เก็บข้อมูลของ DB ไว้ใน **Docker volume หรือ filesystem ของ WSL2** ห้าม bind-mount จากไดรฟ์ `E:\` เพราะ I/O ข้ามระบบไฟล์จะช้ามาก และจะทำให้ผลเพี้ยน
4. **รันซ้ำอย่างน้อย 5 ครั้ง:** รายงานค่า **median** และ **p95** ไม่ใช้ค่าที่ดีที่สุดค่าเดียว
5. **แยก cold กับ warm:** รอบแรกหลัง restart (cache เย็น) กับรอบที่ cache อุ่นแล้ว
6. **ใช้ index ตามที่เหมาะกับแต่ละตัว:** ใส่ index หรือ config ที่สมเหตุสมผลตาม best practice ของแต่ละ DB และจดไว้ทั้งหมด
7. **Durability ต้องเทียบได้:** ตั้งค่าการเขียนลง disk ให้ใกล้เคียงกัน (เช่น ไม่ปิด fsync ตัวเดียว) และระบุไว้ในรายงาน
8. **ใช้ client ภาษาเดียวกัน:** เช่น Python ทั้งหมด เพื่อให้ overhead ของ driver ใกล้เคียงกัน
9. **จดเวอร์ชัน:** บันทึกเวอร์ชันของทุก DB, image tag, driver และสเปกเครื่อง

---

## 5. สเปกเครื่องและข้อจำกัด (Hardware Constraints)

📄 **รายละเอียดอยู่ใน [hardware-constraints.md](hardware-constraints.md)**

สรุปสั้น ๆ: เครื่องมี RAM 16 GB และไดรฟ์ C: ว่างน้อย จึงต้อง **รัน DB ทีละตัว**, จำกัด container ที่ **4 CPU / 6 GB**, ย้ายที่เก็บข้อมูลของ Docker ไปไว้ที่ **D:** และรันขนาด S → M ให้ครบก่อน L

---

## 6. การให้คะแนน (Scoring)

- **แต่ละรอบ:** จัดอันดับ 1, 2, 3, ... ตามตัววัดหลักของรอบนั้น
- **คะแนนต่อรอบ:** อันดับ 1 ได้ N คะแนน (N = จำนวนผู้เข้าแข่งในรอบนั้น) ลดลงทีละ 1 ส่วนตัวที่ไม่รองรับได้ 0
- **ผลสรุป:** ไม่ประกาศผู้ชนะรวมตัวเดียว แต่สรุปเป็น **"โปรไฟล์จุดเด่น"** ของแต่ละตัว เช่น

| DB | เด่นที่สุดในหมวด | อ่อนที่สุดในหมวด | เหมาะกับงาน |
|---|---|---|---|
| (ตัวอย่าง) ClickHouse | B3 Aggregation, E1 Storage | A2 Single Insert | Analytics, log |
| ... | ... | ... | ... |

---

## 7. เครื่องมือที่ใช้

| งาน | เครื่องมือ |
|---|---|
| รัน DB | Docker Compose (1 ไฟล์ รวมทุกตัว เปิดทีละตัวตอนวัด) |
| สร้างข้อมูล | Python + Faker (fix seed), sentence-transformers สำหรับ embedding |
| วัดผล | สคริปต์ Python (`time.perf_counter`) + `docker stats` สำหรับ CPU/RAM |
| ทำกราฟ | Python (matplotlib / plotly) หรือหน้า HTML report |

---

## 8. ขั้นตอนถัดไป

📄 **แผนงานแบ่งเป็น Phase พร้อมระยะเวลาอยู่ใน [roadmap.md](roadmap.md)**


- [ ] ยืนยันรายชื่อผู้เข้าแข่งขัน (ตัวหลัก 7 ตัว + ตัวสำรองที่จะใส่เพิ่ม)
- [ ] ยืนยันรอบการแข่ง (ตัดหรือเพิ่มรอบ)
- [ ] ทำ checklist ใน [hardware-constraints.md](hardware-constraints.md) ให้ครบ (ย้าย Docker ไป D:, เปิด Docker)
- [ ] เขียน `docker-compose.yml`
- [ ] เตรียม dataset ตาม [dataset.md](dataset.md)
- [ ] เขียนสคริปต์ benchmark ทีละหมวด
- [ ] รันจริงและเก็บผล
- [ ] สรุปผลและทำรายงาน

---

## แหล่งอ้างอิง (ข้อมูลกระแสความนิยม)

- [The Database Ladder, 2026-11 (DB-Engines ranking analysis)](https://www.x-cmd.com/blog/261210-database-ladder/)
- [DuckDB: Thank You for 40,000 Stars on GitHub (ส.ค. 2026)](https://duckdb.org/2026/08/05/github-40k-stars.html)
- [DuckDB vs SQLite 2026](https://tech-insider.org/duckdb-vs-sqlite-2026/)
- [Database Trends 2026: Rankings, Growth & Market Shifts](https://engineeringrates.com/research/trends/databases/)
- [Database Ranking: 500+ Databases Compared (Dec 2026)](https://1bench.dev/databases)
- [Best Vector Databases in 2026](https://www.firecrawl.dev/blog/best-vector-databases)
- [Best Databases for Your Product (2026)](https://founden.ai/articles/best-databases-for-your-product-2026)
- [Databases in 2025: A Year in Review (Andy Pavlo, CMU)](https://www.cs.cmu.edu/~pavlo/blog/2026/01/2025-databases-retrospective.html)
- [ClickBench / Fastest OLAP databases](https://clickhouse.com/resources/engineering/fastest-olap-databases)
- [What are the top database platforms in 2026? (Redgate)](https://www.red-gate.com/simple-talk/databases/what-are-the-top-database-platforms-in-2026-a-look-at-the-latest-data/)

> ⚠️ ตัวเลขความนิยมบางส่วนมาจากบทความ blog หรือ ranking ที่ใช้วิธีวัดต่างกัน (GitHub stars, ยอดดาวน์โหลด, คะแนน popularity) จึงควรใช้เป็น "สัญญาณแนวโน้ม" ไม่ใช่ตัวเลขที่แม่นยำ
