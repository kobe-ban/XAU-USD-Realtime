# XAU/USD Data Hub (Python)

ระบบเก็บข้อมูล **XAU/USD (Gold)** แบบ real-time จากหลาย API
แล้วเก็บลง **SQLite** เพื่อใช้วิเคราะห์ภายหลัง — ใช้ Yahoo Finance เป็นหลัก (ฟรี ไม่ต้อง key)

---

## คุณสมบัติ

| หมวด | รายละเอียด |
|---|---|
| **Spot quote** | XAU/USD ปัจจุบัน + related markets (DXY, US10Y, Gold Fut, Silver, Oil, VIX) |
| **OHLC หลาย TF** | 1m, 5m, 15m, 30m, 1h, 1d, 1wk — โหลดได้ทั้งย้อนหลังและ real-time |
| **Historical** | สูงสุดตามที่ Yahoo อนุญาต (1m=7d, 5-30m=60d, 1h=730d, 1d=max) |
| **Indicators** | RSI, MA(20/50/200), EMA, MACD, Bollinger Bands, ATR, Stochastic, ADX |
| **News** | ข่าวจาก Yahoo Finance + Finnhub forex news (filter gold/USD/Fed) |
| **Multi-source** | Yahoo (default), TwelveData, MetalPriceAPI, GoldAPI, Alpha Vantage, Finnhub |
| **Storage** | SQLite ไฟล์เดียว — query ด้วย Python/DBeaver ง่าย |

---

## โครงสร้างโปรเจค

```
forex/
├── README.md
├── requirements.txt
├── .env.example              ← copy เป็น .env ก่อนใช้
├── xau_hub/                  ← package หลัก
│   ├── config.py             ← โหลด env + path + intervals
│   ├── database.py           ← SQLite schema + insert/read helpers
│   ├── indicators.py         ← RSI/MACD/BB/ATR/ADX (pure pandas)
│   └── clients/
│       ├── yahoo.py          ← Yahoo Finance (primary)
│       └── others.py         ← TwelveData/MetalPrice/GoldAPI/AV/Finnhub
├── run_yahoo.py              ← Quick start: Yahoo อย่างเดียวจบใน 1 คำสั่ง
├── run_realtime.py           ← Daemon mode — เก็บข้อมูลต่อเนื่อง
└── examples/
    └── analyze.py            ← ตัวอย่างวิเคราะห์ข้อมูลที่เก็บ
```

หมายเหตุ: โฟลเดอร์ `MQL5/` ยังอยู่ — เป็นเวอร์ชันเก่า ลบทิ้งได้ถ้าไม่ต้องการ

---

## ขั้นตอนติดตั้ง

### 1. ติดตั้ง Python dependencies

```powershell
# สร้าง virtual env (แนะนำ)
python -m venv .venv
.venv\Scripts\Activate.ps1

# ติดตั้ง libraries
pip install -r requirements.txt
```

### 2. ตั้งค่า (optional)

ถ้าใช้แค่ Yahoo Finance — ข้ามขั้นนี้ได้เลย ไม่ต้องสมัครอะไร

ถ้าจะใช้ API อื่นด้วย:

```powershell
copy .env.example .env
notepad .env
```

แล้วใส่ key ที่สมัครจากแต่ละ provider:

| Provider | Key URL |
|---|---|
| TwelveData | https://twelvedata.com (ฟรี 800 req/day) |
| MetalPriceAPI | https://metalpriceapi.com |
| GoldAPI | https://www.goldapi.io |
| Alpha Vantage | https://www.alphavantage.co (default ใช้ `demo` ได้) |
| Finnhub | https://finnhub.io (ฟรี 60/min) |

---

## วิธีใช้งาน

### โหมด 1: รัน Yahoo ครั้งเดียวจบ (แนะนำเริ่มต้น)

```powershell
python run_yahoo.py
```

ทำอะไรบ้าง:
1. สร้าง SQLite schema
2. ดึง spot quote XAU/USD + related markets ทั้งหมด
3. โหลด historical OHLC ทุก interval (1m → 1wk)
4. ดึง related markets history (DXY, US10Y, Gold Fut, ...)
5. ดึงข่าวจาก Yahoo Finance
6. คำนวณ indicators ทุก timeframe

ใช้เวลา ~30-60 วินาที — Database จะอยู่ที่ `data/xauusd_hub.sqlite`

### โหมด 2: เก็บข้อมูล real-time ต่อเนื่อง

```powershell
python run_realtime.py
```

จะรัน loop:
- ทุก 10 วินาที → tick snapshot
- ทุก 60 วินาที → spot quote ทุก API + sync OHLC
- ทุก 5 นาที → คำนวณ indicators ใหม่
- ทุก 15 นาที → ดึงข่าว

กด **Ctrl+C** เพื่อหยุด

### โหมด 3: วิเคราะห์ข้อมูลที่เก็บ

```powershell
python examples/analyze.py
```

แสดง:
- ราคาล่าสุดจากทุก source เทียบกัน
- OHLC ที่เก็บไว้ (count per timeframe)
- 10 แท่งล่าสุดของ H1
- Indicators ล่าสุด + signal (RSI/MACD)
- Correlation ระหว่าง XAU vs DXY vs US10Y
- ข่าวล่าสุด 5 รายการ

---

## โครงสร้าง Database

ไฟล์: `data/xauusd_hub.sqlite`

| ตาราง | คอลัมน์หลัก | ใช้ทำอะไร |
|---|---|---|
| `ticks` | ts, symbol, bid, ask, last, source | snapshot ราคา real-time |
| `ohlc` | ts, symbol, timeframe, open/high/low/close, volume, source | OHLC ทุก TF/source |
| `api_quotes` | fetched_at, source, price, change_pct, raw_json | quote snapshot จากทุก API |
| `indicators` | ts, symbol, timeframe, rsi14, macd, bb_*, atr14, adx14 | technical indicators |
| `news` | event_time, source, headline, summary, related, url | ข่าวที่กระทบราคา |
| `run_log` | ts, level, source, message | debug log |

---

## ตัวอย่างการ Query ด้วย Python

```python
import sqlite3
import pandas as pd
from xau_hub.config import CONFIG

conn = sqlite3.connect(CONFIG.db_path)

# OHLC H1 ล่าสุด 1000 แท่งจาก Yahoo
df = pd.read_sql("""
    SELECT datetime(ts,'unixepoch') AS time, open, high, low, close, volume
    FROM ohlc
    WHERE symbol='XAUUSD=X' AND timeframe='H1' AND source='yahoo'
    ORDER BY ts DESC LIMIT 1000
""", conn, parse_dates=["time"], index_col="time").sort_index()

# Plot
import matplotlib.pyplot as plt
df["close"].plot(); plt.show()

# เทียบราคาทุก source ใน 1 ชม. ล่าสุด
df2 = pd.read_sql("""
    SELECT source, price, datetime(fetched_at,'unixepoch') AS t
    FROM api_quotes
    WHERE fetched_at >= strftime('%s','now') - 3600
    ORDER BY fetched_at DESC
""", conn)

# Correlation XAU vs DXY vs US10Y
from xau_hub import database as db
xau   = db.read_ohlc("XAUUSD=X", "H1")["close"]
dxy   = db.read_ohlc("DX-Y.NYB", "H1")["close"]
us10y = db.read_ohlc("^TNX", "H1")["close"]
print(pd.concat([xau, dxy, us10y], axis=1, keys=["XAU","DXY","US10Y"]).corr())
```

---

## Yahoo Symbols ที่ใช้

| Symbol | ความหมาย |
|---|---|
| `XAUUSD=X` | XAU/USD spot — symbol หลัก |
| `GC=F` | Gold Futures (COMEX) |
| `SI=F` | Silver Futures |
| `DX-Y.NYB` | **DXY (US Dollar Index)** — correlate ผกผันกับทอง |
| `^TNX` | **US 10-Year Treasury Yield** — bond yield สูง → ทองมักลง |
| `CL=F` | WTI Crude Oil |
| `^VIX` | VIX (volatility index) |

---

## ปรับแต่ง

| สิ่งที่อยากทำ | ไปแก้ที่ |
|---|---|
| เปลี่ยน symbol หลัก | `xau_hub/config.py` → `yahoo_primary` |
| เพิ่ม/ลด related markets | `xau_hub/config.py` → `yahoo_related` |
| เปลี่ยน timeframe ที่โหลด | `xau_hub/config.py` → `yahoo_history` |
| ปรับ polling intervals | `.env` → `REALTIME_INTERVAL`, `API_QUOTE_INTERVAL`, ... |
| เพิ่ม indicator ใหม่ | `xau_hub/indicators.py` + คอลัมน์ใน schema |
| เพิ่ม API ใหม่ | สร้างฟังก์ชันใน `xau_hub/clients/others.py` |

---

## Troubleshooting

| ปัญหา | สาเหตุ / วิธีแก้ |
|---|---|
| `yfinance` ดึงข้อมูลไม่ได้ | Yahoo block — รอ 5-10 นาที หรือใช้ `pip install -U yfinance` |
| `429 Too Many Requests` | hit rate limit ของ Yahoo — ลด polling frequency |
| `database is locked` | มี process อื่นเปิดอยู่ — ปิด DBeaver/script อื่นก่อน |
| `alphavantage: response เปล่า` | key `demo` มี rate limit ต่ำมาก — สมัคร free key |
| Yahoo คืน `NaN` ทั้งแถว | ตลาดปิด (เสาร์-อาทิตย์) — เป็นปกติ |

---

## License

ใช้ฟรีเพื่อการศึกษา / การเทรดส่วนตัว ไม่รับประกันความถูกต้องของข้อมูล
#   X A U - U S D - R e a l t i m e  
 