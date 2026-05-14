"""Global configuration — โหลดจาก .env ถ้ามี"""
from __future__ import annotations
import os
from pathlib import Path
from dataclasses import dataclass, field

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    # --- API keys ---
    twelvedata_key: str = os.getenv("TWELVEDATA_API_KEY", "")
    metalprice_key: str = os.getenv("METALPRICE_API_KEY", "")
    goldapi_key: str = os.getenv("GOLDAPI_KEY", "")
    alphavantage_key: str = os.getenv("ALPHAVANTAGE_API_KEY", "demo")
    finnhub_key: str = os.getenv("FINNHUB_API_KEY", "")

    # --- Database ---
    db_path: Path = field(default_factory=lambda: (
        PROJECT_ROOT / os.getenv("XAU_DB_PATH", "data/xauusd_hub.sqlite")
    ))

    # --- HTTP ---
    http_timeout: int = 15

    # --- Intervals (seconds) สำหรับ realtime daemon ---
    realtime_interval: int = int(os.getenv("REALTIME_INTERVAL", "10"))
    api_quote_interval: int = int(os.getenv("API_QUOTE_INTERVAL", "60"))
    ohlc_interval: int = int(os.getenv("OHLC_INTERVAL", "60"))
    news_interval: int = int(os.getenv("NEWS_INTERVAL", "900"))

    # --- Yahoo symbols ---
    # ใช้ Gold Futures (GC=F) เป็น primary เพราะ Yahoo ไม่ support XAUUSD=X แล้ว
    # (Gold Futures correlate กับ spot XAU/USD เกือบ 1.00)
    yahoo_primary: str = "GC=F"
    yahoo_related: dict = field(default_factory=lambda: {
        "SI=F": "SILVER_FUT",       # Silver Futures
        "DX-Y.NYB": "DXY",          # US Dollar Index — correlate ผกผัน
        "^TNX": "US10Y",            # 10Y Treasury Yield
        "CL=F": "CRUDE_OIL",        # WTI Crude
        "^VIX": "VIX",              # ความผันผวน
        "GLD": "GLD_ETF",           # SPDR Gold ETF (proxy)
    })

    # --- Timeframes ที่จะเก็บ (yfinance interval, period) ---
    yahoo_history: list = field(default_factory=lambda: [
        ("1m",  "7d"),
        ("5m",  "60d"),
        ("15m", "60d"),
        ("30m", "60d"),
        ("60m", "730d"),
        ("1d",  "max"),
        ("1wk", "max"),
    ])


CONFIG = Config()

# ทำให้แน่ใจว่าโฟลเดอร์ db มีอยู่
CONFIG.db_path.parent.mkdir(parents=True, exist_ok=True)
