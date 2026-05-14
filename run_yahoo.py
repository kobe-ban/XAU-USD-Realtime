"""Quick start — ดึงข้อมูล XAU/USD ครบทุกอย่างจาก Yahoo Finance ครั้งเดียวจบ

    python run_yahoo.py
"""
from __future__ import annotations
import logging
import sys
import time

# Windows console ใช้ cp874 เป็น default — บังคับ UTF-8 เพื่อแสดงไทย + Unicode
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from rich.logging import RichHandler
from rich.console import Console
from rich.table import Table

from xau_hub import database as db
from xau_hub.clients import yahoo
from xau_hub import indicators
from xau_hub.config import CONFIG


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    handlers=[RichHandler(rich_tracebacks=True, show_path=False)],
)
console = Console()


def main():
    console.rule("[bold yellow]XAU/USD Data Hub — Yahoo Finance")
    console.print(f"[dim]Database: {CONFIG.db_path}")

    # 1) สร้าง schema
    db.init_db()
    console.print("[green]✓[/green] Database schema พร้อมใช้งาน")

    # 2) Quote ปัจจุบัน
    console.rule("[cyan]1. Spot Quote")
    info = yahoo.fetch_quote()
    console.print(f"   XAU/USD = [bold]{info.get('last_price')}[/bold]  "
                  f"(prev {info.get('previous_close')})")

    # 3) Related markets
    console.rule("[cyan]2. Related Markets")
    related = yahoo.fetch_related_markets()
    tbl = Table(title="Markets ที่ correlate กับทอง")
    tbl.add_column("Symbol")
    tbl.add_column("Price", justify="right")
    for k, v in related.items():
        tbl.add_row(k, f"{v}")
    console.print(tbl)

    # 4) Historical OHLC ทุก timeframe
    console.rule("[cyan]3. Historical OHLC (XAU/USD)")
    res = yahoo.fetch_all_history()
    tbl2 = Table(title="OHLC ที่บันทึก")
    tbl2.add_column("Interval/Period")
    tbl2.add_column("Bars", justify="right")
    for k, v in res.items():
        tbl2.add_row(k, str(v))
    console.print(tbl2)

    # 5) Historical ของ related markets (H1 60 วัน)
    console.rule("[cyan]4. Historical related markets")
    yahoo.fetch_related_history(period="60d", interval="1h")

    # 6) ข่าว
    console.rule("[cyan]5. News")
    n_news = yahoo.fetch_news()
    console.print(f"   เก็บข่าว {n_news} รายการ")

    # 7) Indicators ทุก timeframe
    console.rule("[cyan]6. Technical Indicators")
    indicators_res = indicators.compute_all_timeframes(
        CONFIG.yahoo_primary,
        source="yahoo",
        timeframes=("M1", "M5", "M15", "M30", "H1", "D1", "W1"),
    )
    for tf, n in indicators_res.items():
        console.print(f"   {tf}: {n} rows")

    console.rule("[bold green]เสร็จสิ้น")
    console.print(f"ตรวจดูข้อมูลที่ [yellow]{CONFIG.db_path}[/yellow]")
    console.print("ใช้ [bold]python examples/analyze.py[/bold] ดูตัวอย่างวิเคราะห์")


if __name__ == "__main__":
    main()
