"""สร้างรายงานวิเคราะห์ XAU/USD จากข้อมูลใน SQLite database
   ออกเป็นไฟล์ Markdown ที่ data/signal_<timestamp>.md (และ data/signal_latest.md)

   ใช้งาน:
       python examples/signal.py              # save .md + พิมพ์สรุปสั้นๆ
       python examples/signal.py --stdout     # พิมพ์ออก console ทั้งหมด ไม่ save
       python examples/signal.py --silent     # save .md เงียบๆ (สำหรับ cron/scheduler)

   ข้อมูลที่ต้องมีก่อนรัน:
       - ohlc ของ GC=F ใน timeframe M15, M30, H1, D1, W1 (ต้องเก็บ MA200 ได้)
       - indicators table ที่ compute แล้ว
       - api_quotes ล่าสุด
       - (optional) related markets: DX-Y.NYB, ^TNX, SI=F, ^VIX
       - (optional) news
   ถ้ายังไม่มี → รัน `python run_yahoo.py` ก่อน
"""
from __future__ import annotations
import sys
import sqlite3
import argparse
from pathlib import Path
from datetime import datetime

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import numpy as np
from rich.console import Console

from xau_hub import database as db
from xau_hub.config import CONFIG

console = Console()

SYMBOL = CONFIG.yahoo_primary  # "GC=F"
TIMEFRAMES = ["M15", "M30", "H1", "D1", "W1"]
RELATED = {
    "DX-Y.NYB": "DXY",
    "^TNX":     "US10Y",
    "SI=F":     "Silver",
    "^VIX":     "VIX",
    "CL=F":     "Oil",
}


# =============================== data loaders =============================== #

def _conn():
    return sqlite3.connect(CONFIG.db_path)


def _missing_data_check() -> list[str]:
    """คืน list ของปัญหาที่เจอกับข้อมูล"""
    issues = []
    if not CONFIG.db_path.exists():
        return [f"ไม่พบ database {CONFIG.db_path} — รัน `python run_yahoo.py` ก่อน"]

    with _conn() as c:
        # OHLC per TF
        for tf in TIMEFRAMES:
            n = c.execute(
                "SELECT COUNT(*) FROM ohlc WHERE symbol=? AND timeframe=? AND source='yahoo'",
                (SYMBOL, tf),
            ).fetchone()[0]
            if n < 200:
                issues.append(f"OHLC {SYMBOL} {tf} มีแค่ {n} แท่ง (ต้องการ ≥200 สำหรับ MA200)")

        # Indicators per TF
        for tf in TIMEFRAMES:
            n = c.execute(
                "SELECT COUNT(*) FROM indicators WHERE symbol=? AND timeframe=?",
                (SYMBOL, tf),
            ).fetchone()[0]
            if n == 0:
                issues.append(f"indicators {SYMBOL} {tf} ยังไม่ได้คำนวณ")

        # Latest quote
        last_quote = c.execute(
            "SELECT MAX(fetched_at) FROM api_quotes WHERE symbol=?",
            (SYMBOL,),
        ).fetchone()[0]
        if not last_quote:
            issues.append(f"ไม่มี quote ของ {SYMBOL} ใน api_quotes")
        else:
            age_min = (datetime.now().timestamp() - last_quote) / 60
            if age_min > 60:
                issues.append(f"Quote ล่าสุดเก่า {age_min:.0f} นาที (รัน run_yahoo.py ใหม่)")

        # Related markets (warning only — ไม่ block)
        for rsym in RELATED:
            n = c.execute(
                "SELECT COUNT(*) FROM ohlc WHERE symbol=? AND timeframe='H1'",
                (rsym,),
            ).fetchone()[0]
            if n == 0:
                issues.append(f"ไม่มี OHLC ของ {rsym} ({RELATED[rsym]}) — correlation จะข้าม")
    return issues


def _latest_quote() -> dict:
    with _conn() as c:
        row = c.execute(
            "SELECT price, change_pct, fetched_at FROM api_quotes "
            "WHERE symbol=? ORDER BY id DESC LIMIT 1", (SYMBOL,)
        ).fetchone()
    if not row:
        return {}
    return {
        "price": row[0],
        "change_pct": row[1],
        "time": datetime.fromtimestamp(row[2]),
    }


def _last_indicator_row(tf: str) -> pd.Series | None:
    with _conn() as c:
        df = pd.read_sql_query(
            "SELECT * FROM indicators WHERE symbol=? AND timeframe=? "
            "ORDER BY ts DESC LIMIT 1", c, params=(SYMBOL, tf)
        )
    return df.iloc[0] if not df.empty else None


def _ohlc(tf: str, limit: int = 300) -> pd.DataFrame:
    return db.read_ohlc(SYMBOL, tf, source="yahoo", limit=limit)


# =============================== analysis bits =============================== #

def _signal_tf(tf: str, last_close: float) -> dict | None:
    """สรุปสัญญาณของ 1 timeframe"""
    r = _last_indicator_row(tf)
    if r is None:
        return None
    ma20, ma50, ma200 = r["ma20"], r["ma50"], r["ma200"]
    macd, sig, adx = r["macd"], r["macd_signal"], r["adx14"]
    rsi = r["rsi14"]
    bbu, bbl = r["bb_upper"], r["bb_lower"]
    bb_pos = (last_close - bbl) / (bbu - bbl) * 100 if (bbu - bbl) else 50

    rsi_zone = "OB" if rsi > 70 else "OS" if rsi < 30 else "Neu"
    macd_pos = "Bull" if macd > sig else "Bear"
    trend = "Strong" if adx > 25 else "Moderate" if adx > 20 else "Weak"

    # Score: +1 above MA, -1 below; bullish MACD +1; bearish -1
    score = 0
    score += 1 if last_close > ma20 else -1
    score += 1 if last_close > ma50 else -1
    score += 1 if last_close > ma200 else -1
    score += 1 if macd > sig else -1
    score += 1 if macd > 0 else -1

    return {
        "close": last_close,
        "rsi": rsi, "rsi_zone": rsi_zone,
        "ma20": ma20, "ma50": ma50, "ma200": ma200,
        "macd": macd, "macd_signal": sig, "macd_pos": macd_pos,
        "adx": adx, "trend": trend,
        "bb_upper": bbu, "bb_lower": bbl, "bb_pos": bb_pos,
        "score": score,
    }


def _key_levels() -> dict:
    """หา support/resistance"""
    d30 = _ohlc("D1", 30)
    d_all = _ohlc("D1", 10000)
    h24 = _ohlc("H1", 24)

    if d30.empty:
        return {}

    return {
        "current": d30["close"].iloc[-1],
        "h24_high": h24["high"].max() if not h24.empty else None,
        "h24_low":  h24["low"].min() if not h24.empty else None,
        "swing_high_30d": d30["high"].max(),
        "swing_low_30d":  d30["low"].min(),
        "ath_high": d_all["high"].max(),
        "ath_close": d_all["close"].max(),
    }


def _changes() -> dict:
    d = _ohlc("D1", 300)
    if d.empty:
        return {}
    last = d["close"].iloc[-1]
    out = {}
    for n, label in [(1,"1D"), (5,"5D"), (10,"10D"), (20,"1M"),
                     (60,"3M"), (120,"6M"), (250,"1Y")]:
        if len(d) > n:
            prev = d["close"].iloc[-1-n]
            out[label] = (last - prev) / prev * 100
    return out


def _correlation() -> pd.DataFrame | None:
    def s(sym):
        x = db.read_ohlc(sym, "H1", source="yahoo", limit=2000)
        return x["close"].resample("1h").last() if not x.empty else x

    series = {"XAU": s(SYMBOL)}
    for rsym, label in RELATED.items():
        ser = s(rsym)
        if not ser.empty:
            series[label] = ser
    if len(series) < 2:
        return None
    merged = pd.concat(series, axis=1).dropna()
    return merged.corr() if not merged.empty else None


def _drivers() -> dict:
    """ดู % change ของ DXY, US10Y, Silver — drivers ของทอง"""
    out = {}
    for sym, label in RELATED.items():
        d = db.read_ohlc(sym, "D1", source="yahoo", limit=10)
        if len(d) < 2:
            # ลอง H1 แทนสำหรับ market ที่ไม่มี D1
            d = db.read_ohlc(sym, "H1", source="yahoo", limit=48)
            if len(d) < 2:
                continue
        chg1 = (d["close"].iloc[-1] - d["close"].iloc[-2]) / d["close"].iloc[-2] * 100
        chg_n = 5 if len(d) >= 6 else len(d)-1
        chg5 = (d["close"].iloc[-1] - d["close"].iloc[-1-chg_n]) / d["close"].iloc[-1-chg_n] * 100
        out[label] = {"price": d["close"].iloc[-1], "d1": chg1, "d5": chg5}
    return out


def _news(limit: int = 10) -> pd.DataFrame:
    with _conn() as c:
        df = pd.read_sql_query(
            "SELECT datetime(event_time,'unixepoch','localtime') AS time, "
            "source, headline FROM news ORDER BY event_time DESC LIMIT ?",
            c, params=(limit,),
        )
    return df


def _seven_days() -> pd.DataFrame:
    return _ohlc("D1", 7)


# =============================== bias logic =============================== #

def _compute_bias(signals: dict[str, dict]) -> tuple[str, str, str, list[str]]:
    """คืน (short, mid, long, reasons[])"""
    reasons = []
    s_short = sum(signals[tf]["score"] for tf in ("M15", "M30", "H1") if tf in signals)
    s_mid = signals.get("D1", {}).get("score", 0)
    s_long = signals.get("W1", {}).get("score", 0)

    def lbl(score):
        if score >= 3:  return "Bullish"
        if score >= 1:  return "Mildly Bullish"
        if score <= -3: return "Bearish"
        if score <= -1: return "Mildly Bearish"
        return "Neutral"

    short = lbl(s_short)
    mid = lbl(s_mid)
    long = lbl(s_long)

    if "H1" in signals and signals["H1"]["macd_pos"] == "Bull" and signals["H1"]["macd"] < 0:
        reasons.append("H1 MACD เพิ่ง cross bullish จาก zone ติดลบ (early reversal signal)")
    if "D1" in signals:
        d = signals["D1"]
        if d["close"] > d["ma20"] and d["close"] < d["ma50"]:
            reasons.append("D1 ติดอยู่ระหว่าง MA20 (support) กับ MA50 (resistance) — range-bound")
    if "W1" in signals:
        w = signals["W1"]
        if w["adx"] > 25 and w["close"] > w["ma200"]:
            reasons.append(f"W1 trend แข็งแรง (ADX={w['adx']:.0f}) เหนือ MA200 มาก = bull market ใหญ่ยังอยู่")
        if w["close"] < w["ma20"]:
            reasons.append("W1 ยังอยู่ใต้ MA20 — correction ในเทรนด์ขาขึ้นยังไม่จบ")

    return short, mid, long, reasons


# =============================== rendering =============================== #

def render_report() -> str:
    issues = _missing_data_check()
    fatal = any("รัน `python run_yahoo.py` ก่อน" in i for i in issues)

    lines = []
    now = datetime.now()
    lines.append(f"# XAU/USD Signal Report")
    lines.append("")
    lines.append(f"**สร้างเมื่อ**: {now:%Y-%m-%d %H:%M:%S}")
    lines.append(f"**Symbol**: `{SYMBOL}` (Gold Futures, COMEX)  ")
    lines.append(f"**Database**: `{CONFIG.db_path.name}`")
    lines.append("")

    if issues:
        lines.append("## ⚠️ คำเตือนข้อมูล")
        lines.append("")
        for i in issues:
            lines.append(f"- {i}")
        lines.append("")
        if fatal:
            lines.append("**หยุดวิเคราะห์เพราะข้อมูลหลักหายไป**")
            return "\n".join(lines)

    quote = _latest_quote()
    levels = _key_levels()
    changes = _changes()
    current = levels.get("current") or (quote.get("price") if quote else 0)
    if not current:
        lines.append("**ไม่มี OHLC หรือ quote ใน database — รัน run_yahoo.py ก่อน**")
        return "\n".join(lines)
    signals = {}
    for tf in TIMEFRAMES:
        s = _signal_tf(tf, current)
        if s is not None:
            signals[tf] = s
    short_b, mid_b, long_b, reasons = _compute_bias(signals)
    corr = _correlation()
    drivers = _drivers()
    news_df = _news(10)
    week_df = _seven_days()

    # ----- Snapshot ----- #
    lines.append("## 📊 Snapshot")
    lines.append("")
    if quote:
        lines.append(f"| ราคา | Δ% | Time | ห่างจาก ATH |")
        lines.append(f"|---|---|---|---|")
        ath_pct = (levels["ath_high"] - quote["price"]) / levels["ath_high"] * 100
        lines.append(f"| **{quote['price']:.2f}** USD | {quote['change_pct']:+.2f}% | "
                     f"{quote['time']:%Y-%m-%d %H:%M} | -{ath_pct:.2f}% "
                     f"(ATH = {levels['ath_high']:.2f}) |")
        lines.append("")

    if changes:
        lines.append("**Performance:**")
        lines.append("")
        line = " | ".join(f"{lbl}: **{chg:+.2f}%**" for lbl, chg in changes.items())
        lines.append(line)
        lines.append("")

    # ----- Bias ----- #
    lines.append("## 🎯 Bias สรุป")
    lines.append("")
    lines.append(f"| Horizon | Bias |")
    lines.append(f"|---|---|")
    lines.append(f"| **ระยะสั้น (M15-H1)** | {short_b} |")
    lines.append(f"| **ระยะกลาง (D1)** | {mid_b} |")
    lines.append(f"| **ระยะยาว (W1)** | {long_b} |")
    lines.append("")
    if reasons:
        lines.append("**เหตุผลหลัก:**")
        for r in reasons:
            lines.append(f"- {r}")
        lines.append("")

    # ----- Multi-TF table ----- #
    lines.append("## 🔍 สัญญาณ Multi-Timeframe")
    lines.append("")
    lines.append("| TF | Close | RSI | vs MA20 | vs MA50 | vs MA200 | MACD | ADX | BB Pos |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for tf in TIMEFRAMES:
        s = signals.get(tf)
        if not s: continue
        f = lambda x, m: "↑" if x > m else "↓"
        lines.append(
            f"| **{tf}** | {s['close']:.2f} | {s['rsi']:.1f} ({s['rsi_zone']}) | "
            f"{f(s['close'], s['ma20'])} {s['ma20']:.2f} | "
            f"{f(s['close'], s['ma50'])} {s['ma50']:.2f} | "
            f"{f(s['close'], s['ma200'])} {s['ma200']:.2f} | "
            f"{s['macd_pos']} ({s['macd']:+.2f}/{s['macd_signal']:+.2f}) | "
            f"{s['adx']:.0f} ({s['trend']}) | "
            f"{s['bb_pos']:.0f}% |"
        )
    lines.append("")

    # ----- Key levels ----- #
    if levels:
        lines.append("## 🎯 Key Levels")
        lines.append("")
        lines.append("| Type | ราคา | หมายเหตุ |")
        lines.append("|---|---|---|")
        d1 = signals.get("D1", {})
        w1 = signals.get("W1", {})
        if w1.get("ma20"):
            lines.append(f"| 🟠 W1 MA20 (R) | {w1['ma20']:.2f} | resistance สำคัญ |")
        if d1.get("ma50"):
            lines.append(f"| 🟡 D1 MA50 (R) | {d1['ma50']:.2f} | ต้องผ่านเพื่อ flip bullish |")
        lines.append(f"| 🔴 Swing High 30d | {levels['swing_high_30d']:.2f} | |")
        lines.append(f"| ⚪ **ราคาปัจจุบัน** | **{levels['current']:.2f}** | |")
        if levels.get("h24_low"):
            lines.append(f"| 🟢 24h Low | {levels['h24_low']:.2f} | immediate support |")
        if d1.get("ma20"):
            lines.append(f"| 🟢 D1 MA20 (S) | {d1['ma20']:.2f} | |")
        lines.append(f"| 🟢🟢 Swing Low 30d | {levels['swing_low_30d']:.2f} | หลุด = bearish ชัด |")
        lines.append("")

    # ----- 7-day pattern ----- #
    if not week_df.empty:
        lines.append("## 📅 7 วันล่าสุด")
        lines.append("")
        lines.append("| วันที่ | Open | Close | Δ |")
        lines.append("|---|---|---|---|")
        for i in range(len(week_df)):
            o = week_df["open"].iloc[i]
            c = week_df["close"].iloc[i]
            chg = c - o
            arrow = "▲" if chg > 0 else "▼" if chg < 0 else "─"
            t = week_df.index[i].strftime('%Y-%m-%d')
            lines.append(f"| {t} | {o:.2f} | {c:.2f} | {arrow} {chg:+.2f} |")
        lines.append("")

    # ----- Drivers ----- #
    if drivers:
        lines.append("## 🌐 Macro Drivers")
        lines.append("")
        lines.append("| Market | Price | 1D | 5D |")
        lines.append("|---|---|---|---|")
        for label, v in drivers.items():
            lines.append(f"| {label} | {v['price']:.2f} | {v['d1']:+.2f}% | {v['d5']:+.2f}% |")
        lines.append("")

    # ----- Correlation ----- #
    if corr is not None:
        lines.append("## 🔗 Correlation (60 days, hourly)")
        lines.append("")
        xau_corr = corr["XAU"].drop("XAU").round(3)
        lines.append("| vs | Correlation | ความหมาย |")
        lines.append("|---|---|---|")
        for name, val in xau_corr.items():
            if val >= 0.7:    note = "ไปด้วยกันแรง"
            elif val >= 0.4:  note = "ไปด้วยกันปานกลาง"
            elif val >= -0.4: note = "อิสระ"
            elif val >= -0.7: note = "ตรงข้ามปานกลาง"
            else:             note = "**ตรงข้ามแรง** (driver สำคัญ)"
            lines.append(f"| XAU vs {name} | {val:+.3f} | {note} |")
        lines.append("")

    # ----- News ----- #
    if not news_df.empty:
        lines.append("## 📰 ข่าวล่าสุด")
        lines.append("")
        for _, r in news_df.iterrows():
            head = r["headline"][:120]
            lines.append(f"- `{r['time']}` — {head}")
        lines.append("")

    # ----- Scenarios ----- #
    lines.append("## 🎬 Scenarios")
    lines.append("")
    lines.append("| Scenario | Trigger | Target |")
    lines.append("|---|---|---|")
    if d1.get("ma50"):
        lines.append(f"| 🟢 Bullish breakout | ปิด D1 เหนือ **{d1['ma50']:.2f}** | "
                     f"→ {levels['swing_high_30d']:.2f} |")
    lines.append(f"| ⚪ Range | ติด {levels.get('h24_low', 0):.2f} - "
                 f"{d1.get('ma50', 0):.2f} | swing trade |")
    lines.append(f"| 🔴 Bearish breakdown | หลุด **{levels['swing_low_30d']:.2f}** | "
                 f"ลงต่อ |")
    lines.append("")

    # ----- Disclaimer ----- #
    lines.append("---")
    lines.append("")
    lines.append("## ⚠️ Disclaimer")
    lines.append("")
    lines.append("- รายงานนี้สร้างอัตโนมัติจากข้อมูลใน SQLite — **ไม่ใช่คำแนะนำการลงทุน**")
    lines.append(f"- Data freshness: quote ล่าสุด `{quote['time']:%Y-%m-%d %H:%M}` "
                 if quote else "")
    lines.append("- ไม่ได้ factor in: FOMC events, geopolitical shocks, COT positioning")
    lines.append("- รัน `python run_realtime.py` ทิ้งไว้เพื่อให้ข้อมูลใหม่อยู่เสมอ")
    lines.append("")

    return "\n".join(lines)


# =============================== main =============================== #

def main():
    ap = argparse.ArgumentParser(description="สร้างรายงาน signal XAU/USD เป็น Markdown")
    ap.add_argument("--stdout", action="store_true", help="พิมพ์ออก console แทน save file")
    ap.add_argument("--silent", action="store_true", help="ไม่พิมพ์ output (สำหรับ scheduler)")
    ap.add_argument("--out", type=str, default=None, help="path ของไฟล์ output (เลือกเอง)")
    args = ap.parse_args()

    report = render_report()

    if args.stdout:
        print(report)
        return

    # save
    out_dir = CONFIG.db_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = Path(args.out) if args.out else out_dir / f"signal_{ts}.md"
    out_path.write_text(report, encoding="utf-8")

    latest = out_dir / "signal_latest.md"
    latest.write_text(report, encoding="utf-8")

    if not args.silent:
        console.print(f"[green]✓[/green] รายงานบันทึกที่ [yellow]{out_path}[/yellow]")
        console.print(f"[green]✓[/green] copy ล่าสุด [yellow]{latest}[/yellow]")
        # สรุปสั้นที่ console
        lines = report.split("\n")
        for i, ln in enumerate(lines):
            if ln.startswith("## 🎯 Bias"):
                console.rule("[bold cyan]Bias สรุป (จากไฟล์)")
                for j in range(i, min(i+10, len(lines))):
                    console.print(lines[j])
                break


if __name__ == "__main__":
    main()
