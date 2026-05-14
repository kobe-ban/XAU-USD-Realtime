"""Daemon mode — เก็บข้อมูล real-time ต่อเนื่อง

    python run_realtime.py
    (กด Ctrl+C เพื่อหยุด)
"""
from __future__ import annotations
import logging
import subprocess
import time
import signal
import sys
from pathlib import Path

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

from rich.logging import RichHandler
from rich.console import Console

from xau_hub import database as db
from xau_hub.config import CONFIG
from xau_hub.clients import yahoo
from xau_hub.clients import others
from xau_hub import indicators


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    handlers=[RichHandler(rich_tracebacks=True, show_path=False)],
)
console = Console()
log = logging.getLogger("realtime")

_running = True

SIGNAL_SCRIPT = Path(__file__).resolve().parent / "examples" / "signal.py"
SIGNAL_INTERVAL = 300   # วินาที — สร้างรายงาน signal_latest.md ทุก 5 นาที


def _generate_signal_report():
    """เรียก examples/signal.py แบบ subprocess (isolated) เพื่อสร้าง signal_latest.md"""
    try:
        result = subprocess.run(
            [sys.executable, str(SIGNAL_SCRIPT), "--silent"],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            log.info("[Signal] อัปเดต signal_latest.md")
        else:
            log.warning("[Signal] script exit=%d: %s",
                        result.returncode, result.stderr.strip()[:200])
    except subprocess.TimeoutExpired:
        log.error("[Signal] script timeout > 30s — ข้าม")
    except Exception as e:
        log.error("[Signal] ล้มเหลว: %s", e)


def _handle_sigint(signum, frame):
    global _running
    console.print("\n[yellow]กำลังหยุด...[/yellow]")
    _running = False


signal.signal(signal.SIGINT, _handle_sigint)
signal.signal(signal.SIGTERM, _handle_sigint)


def initial_load():
    """โหลด historical + indicators ครั้งแรก"""
    console.rule("[cyan]Initial load")
    yahoo.fetch_all_history()
    yahoo.fetch_related_history(period="60d", interval="1h")
    yahoo.fetch_news()

    # API อื่นๆ ที่มี key
    others.collect_all_quotes()

    # indicators
    indicators.compute_all_timeframes(
        CONFIG.yahoo_primary, source="yahoo",
        timeframes=("M1", "M5", "M15", "M30", "H1", "D1"),
    )


def main():
    db.init_db()
    initial_load()
    # สร้าง signal report ครั้งแรกหลัง initial load (indicators เพิ่ง compute)
    _generate_signal_report()

    console.rule("[bold green]Real-time loop เริ่มทำงาน")
    console.print(
        f"realtime={CONFIG.realtime_interval}s  "
        f"api={CONFIG.api_quote_interval}s  "
        f"ohlc={CONFIG.ohlc_interval}s  "
        f"news={CONFIG.news_interval}s  "
        f"signal={SIGNAL_INTERVAL}s"
    )
    console.print("[dim]กด Ctrl+C เพื่อหยุด[/dim]")

    last_rt = 0
    last_api = 0
    last_ohlc = 0
    last_news = 0
    last_indi = 0
    last_signal = int(time.time())   # เพิ่งสร้างไป — เริ่มนับใหม่

    while _running:
        now = int(time.time())

        if now - last_rt >= CONFIG.realtime_interval:
            yahoo.fetch_tick_snapshot()
            last_rt = now

        if now - last_api >= CONFIG.api_quote_interval:
            yahoo.fetch_quote()
            yahoo.fetch_related_markets()
            others.collect_all_quotes()
            last_api = now

        if now - last_ohlc >= CONFIG.ohlc_interval:
            # อัปเดต OHLC แท่งล่าสุดทุก timeframe
            for interval, _ in [("1m", "1d"), ("5m", "5d"), ("15m", "5d"),
                                ("60m", "5d"), ("1d", "1mo")]:
                yahoo.fetch_history(CONFIG.yahoo_primary, interval,
                                    {"1m": "1d", "5m": "5d", "15m": "5d",
                                     "60m": "5d", "1d": "1mo"}[interval])
            last_ohlc = now

        if now - last_indi >= 300:  # คำนวณ indicators ใหม่ทุก 5 นาที
            indicators.compute_all_timeframes(
                CONFIG.yahoo_primary, source="yahoo",
                timeframes=("M1", "M5", "M15", "H1"),
            )
            last_indi = now

        if now - last_news >= CONFIG.news_interval:
            yahoo.fetch_news()
            others.finnhub_news()
            last_news = now

        if now - last_signal >= SIGNAL_INTERVAL:
            _generate_signal_report()
            last_signal = now

        time.sleep(1)

    console.print("[green]หยุดแล้ว[/green]")


if __name__ == "__main__":
    main()
