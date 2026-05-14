"""ตัวอย่างวิเคราะห์ข้อมูลจาก SQLite ที่เก็บไว้

    python examples/analyze.py
"""
from __future__ import annotations
import sys
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
from rich.console import Console
from rich.table import Table

from xau_hub import database as db
from xau_hub.config import CONFIG

console = Console()


def section(title):
    console.rule(f"[bold cyan]{title}")


def main():
    console.print(f"[dim]Database: {CONFIG.db_path}")
    if not CONFIG.db_path.exists():
        console.print("[red]ไม่เจอ database — รัน python run_yahoo.py ก่อน[/red]")
        return

    # ---------- 1) Latest gold quote จากทุก source ---------- #
    section("1. ราคาทองล่าสุดจากทุก source")
    with db.connect() as conn:
        df = pd.read_sql_query("""
            SELECT source, symbol, price, change_pct,
                   datetime(fetched_at,'unixepoch','localtime') AS time
            FROM api_quotes
            WHERE id IN (SELECT MAX(id) FROM api_quotes
                         WHERE symbol IN ('GC=F','XAU/USD','XAUUSD=X','OANDA:XAU_USD')
                         GROUP BY source, symbol)
            ORDER BY source
        """, conn)
    tbl = Table()
    tbl.add_column("Source"); tbl.add_column("Symbol")
    tbl.add_column("Price", justify="right")
    tbl.add_column("Δ%", justify="right"); tbl.add_column("Time")
    for _, r in df.iterrows():
        tbl.add_row(r["source"], r["symbol"], f"{r['price']:.2f}",
                    f"{r['change_pct']:+.2f}%", str(r["time"]))
    console.print(tbl)

    # ---------- 2) OHLC summary ---------- #
    section("2. OHLC ที่เก็บไว้ (count per timeframe)")
    with db.connect() as conn:
        df = pd.read_sql_query("""
            SELECT symbol, timeframe, source, COUNT(*) AS bars,
                   datetime(MIN(ts),'unixepoch','localtime') AS first_bar,
                   datetime(MAX(ts),'unixepoch','localtime') AS last_bar
            FROM ohlc GROUP BY symbol, timeframe, source
            ORDER BY symbol, source, timeframe
        """, conn)
    console.print(df.to_string(index=False))

    # ---------- 3) Latest 10 bars (H1 XAU/USD จาก Yahoo) ---------- #
    section("3. OHLC H1 XAU/USD ล่าสุด 10 แท่ง")
    h1 = db.read_ohlc(CONFIG.yahoo_primary, "H1", source="yahoo", limit=10)
    console.print(h1.to_string())

    # ---------- 4) Indicators ล่าสุด ---------- #
    section("4. Technical indicators ล่าสุด (H1 XAU/USD)")
    with db.connect() as conn:
        df = pd.read_sql_query("""
            SELECT datetime(ts,'unixepoch','localtime') AS time,
                   rsi14, ma20, ma50, ma200, macd, macd_signal,
                   bb_upper, bb_middle, bb_lower, atr14, adx14
            FROM indicators
            WHERE symbol=? AND timeframe='H1'
            ORDER BY ts DESC LIMIT 5
        """, conn, params=(CONFIG.yahoo_primary,))
    console.print(df.to_string(index=False))

    # ---------- 5) Signal ง่ายๆ ---------- #
    section("5. Signal ปัจจุบัน (จาก H1)")
    if not df.empty:
        last = df.iloc[0]
        rsi = last["rsi14"]
        macd = last["macd"]; macd_sig = last["macd_signal"]
        signals = []
        if pd.notna(rsi):
            if rsi > 70: signals.append("[red]RSI overbought[/red]")
            elif rsi < 30: signals.append("[green]RSI oversold[/green]")
            else: signals.append(f"RSI = {rsi:.1f} (กลาง)")
        if pd.notna(macd) and pd.notna(macd_sig):
            if macd > macd_sig:
                signals.append("[green]MACD > Signal (bullish)[/green]")
            else:
                signals.append("[red]MACD < Signal (bearish)[/red]")
        for s in signals:
            console.print(f"  • {s}")

    # ---------- 6) Correlation gold ↔ DXY, US10Y, Silver, Oil ---------- #
    section("6. Correlation ในรอบ 60 วัน (resample เป็นรายชั่วโมง)")
    try:
        def _close_1h(sym):
            s = db.read_ohlc(sym, "H1", source="yahoo", limit=2000)["close"]
            return s.resample("1h").last() if not s.empty else s

        merged = pd.concat({
            "XAU":    _close_1h(CONFIG.yahoo_primary),
            "DXY":    _close_1h("DX-Y.NYB"),
            "US10Y":  _close_1h("^TNX"),
            "Silver": _close_1h("SI=F"),
            "Oil":    _close_1h("CL=F"),
            "VIX":    _close_1h("^VIX"),
        }, axis=1).dropna()
        if merged.empty:
            console.print("[yellow]ไม่มี overlap สำหรับ correlation[/yellow]")
        else:
            console.print(f"[dim](rows aligned: {len(merged)})[/dim]")
            console.print(merged.corr().round(3).to_string())
    except Exception as e:
        console.print(f"[yellow]ข้าม correlation: {e}[/yellow]")

    # ---------- 7) Recent news ---------- #
    section("7. ข่าวล่าสุด 5 รายการ")
    with db.connect() as conn:
        df = pd.read_sql_query("""
            SELECT datetime(event_time,'unixepoch','localtime') AS time,
                   source, headline
            FROM news ORDER BY event_time DESC LIMIT 5
        """, conn)
    console.print(df.to_string(index=False))


if __name__ == "__main__":
    main()
