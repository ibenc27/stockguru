# StockGuru (โหมด EMA รายสัปดาห์)

สแกน S&P 500 ทุกวัน แล้วแสดงเฉพาะหุ้นที่ราคาลงมา "ถึง" แนว EMA89 หรือ EMA200 แบบรายสัปดาห์
(ราคา <= EMA x 1.03) พร้อมราคาปัจจุบัน, EMA89, EMA200, ต่ำสุด/สูงสุด 52 สัปดาห์
ตัวที่ยังไม่ถึงแนวไม่แสดง ยกเว้นหุ้นที่ติดตามเอง (แท็บ "ติดตามเอง")

เพิ่มหุ้นที่ต้องการ: แก้ไฟล์ `data/watchlist.txt` บน GitHub (ทำจากมือถือได้) หรือกด Run workflow แล้วกรอกช่อง tickers (ใช้ครั้งเดียว)

โค้ดประเมินมูลค่าแบบพื้นฐาน (valuation/scoring/analysis) ยังอยู่ในโปรเจกต์แต่ไม่ได้ใช้ในการสแกนแล้ว

# StockGuru (หุ้นสหรัฐ) - ต้นแบบ

## ใช้งานบนมือถืออย่างเดียว (GitHub Actions + Pages, ฟรี)
1. สร้าง repository สาธารณะชื่อ `stockguru` แล้วอัปโหลดโค้ดทั้งโฟลเดอร์นี้ (รวม `.github/workflows/daily.yml`)
2. Settings > Pages > Source: เลือก **GitHub Actions**
3. (ไม่บังคับ) Settings > Secrets and variables > Actions > New repository secret ชื่อ `GEMINI_API_KEY` เพื่อเปิดส่วนข่าว AI
4. แท็บ Actions > "Update stocks and publish site" > Run workflow (หลังจากนั้นรันเองทุกเช้าวันจันทร์-ศุกร์ เวลาไทย)
5. เปิด `https://<ชื่อ GitHub>.github.io/stockguru/` ในมือถือ แล้ว Add to Home Screen ได้

ข้อควรรู้: ฟรีของ GitHub Pages ต้องใช้ repo สาธารณะ หน้าเว็บจึงเปิดได้ทุกคนที่มีลิงก์ (คีย์ใน Secrets ไม่ถูกเปิดเผย)

## ระบบสแกนแบบกรองเป็นขั้น
- ด่าน 1: สแกน S&P 500 ทั้งหมดด้วยข้อมูลสรุปของแต่ละตัว (1 คำขอ/ตัว) คัดตัวที่คุณภาพ >= 50 และราคาไม่สูงกว่าทุกวิธีประเมิน
- ด่าน 2: วิเคราะห์ลึกเฉพาะตัวที่ผ่าน (เพิ่ม P/E ย้อนหลัง, สูงสุด 150 ตัว)
- ข่าว + AI: เฉพาะ 15 ตัวที่ส่วนต่างมากสุดในกลุ่ม "น่าสนใจ/ราคาใกล้เคียงมูลค่า"
- ถ้าดึงข้อมูลได้น้อยกว่า 50% ของรายชื่อ งานจะล้มเหลวและไม่เผยแพร่ผล (หน้าเว็บเดิมยังอยู่)
- ถ้าดึงรายชื่อ S&P 500 ไม่ได้ จะใช้ `data/universe.txt` แทน และแจ้งบนหน้าเว็บ
- รันเร็ว ๆ ด้วยรายชื่อเล็ก: `python update.py --small`

## รันบนเครื่องคุณ
    pip install -r requirements.txt
    python update.py --demo      # ลองด้วยข้อมูลสมมติก่อน (ไม่ใช้เน็ต)
    uvicorn server:app --reload  # เปิด http://localhost:8000

## ใช้ข้อมูลจริง
    python update.py             # ดึงหุ้นใน data/universe.txt ผ่าน yfinance (ใช้เวลาไม่กี่นาที)
ตั้งให้รันทุกวันหลังตลาดสหรัฐปิด (cron / Task Scheduler)

## เพิ่มข่าว + ข้อดีข้อเสียจาก AI
**แบบฟรี (ค่าเริ่มต้น): Gemini**
1. สร้างคีย์ที่ https://aistudio.google.com/apikey
2. `export GEMINI_API_KEY=...`  (Windows: `set GEMINI_API_KEY=...`)
3. `python update.py --news`

**แบบ Claude:** `pip install anthropic`, ตั้ง `GURU_PROVIDER=claude` และ `ANTHROPIC_API_KEY=...`

- เปลี่ยนโมเดลด้วย `GURU_MODEL` (ค่าเริ่มต้น Gemini = `gemini-flash-latest` ถ้าใช้ไม่ได้ ดูชื่อโมเดลที่ใช้ได้ใน AI Studio)
- รุ่นฟรีจำกัดจำนวนครั้ง ระบบหน่วงเวลา ~13 วินาทีต่อครั้งและลองใหม่เมื่อโดนจำกัด ทำเฉพาะหุ้น "น่าสนใจ"/"ราคาใกล้เคียงมูลค่า"
- ถ้า AI ล้มเหลวตัวไหน ระบบข้ามข่าวของตัวนั้นและยังเก็บผลประเมินมูลค่าไว้
- AI ไม่แก้ตัวเลขมูลค่า ทำหน้าที่เพิ่มบริบทเท่านั้น

## ทดสอบสูตร
    PYTHONPATH=. python tests/test_analysis.py
    PYTHONPATH=. python tests/test_guru.py

## ปรับเกณฑ์
- app/analysis.py: MIN_QUALITY, MIN_MARGIN_OF_SAFETY
- app/scoring.py: น้ำหนักคะแนนคุณภาพ
- app/valuation.py: discount rate (ค่าเริ่มต้น 10%), growth cap

หมายเหตุ: yfinance ฟรีสำหรับใช้ส่วนตัว/ทดลอง ถ้าเปิดเป็นบริการให้คนอื่นต้องใช้ข้อมูลที่มีลิขสิทธิ์
