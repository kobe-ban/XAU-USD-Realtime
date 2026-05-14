"""Yahoo Finance client — primary source (ฟรี ไม่ต้อง API key)

ใช้ yfinance สำหรับงานหลัก + fallback เรียก HTTP ตรงสำหรับ endpoint ที่ไม่มีใน lib
"""
from __future__ import annotations
import time
import logging
from datetime import datetime, timezone
from typing import Iterable, Optional

import pandas as pd
import yfinance as yf

from ..config import CONFIG
from .. import database as db

log = logging.getLogger(__name__)


# yfinance interval -> ชื่อ timeframe ใน database
TF_MAP = {
    "1m": "M1", "2m": "M2", "5m": "M5", "15m": "M15", "30m": "M30",
    "60m": "H1", "90m": "M90", "1h": "H1",
    "1d": "D1", "5d": "D5", "1wk": "W1", "1mo": "MN1", "3mo": "MN3",
}


def fetch_quote(symbol: str = None) -> dict:
    """ดึง quote ปัจจุบัน + บันทึก api_quotes"""
    symbol = symbol or CONFIG.yahoo_primary
    ticker = yf.Ticker(symbol)
    info = {}
    try:
        # fast_info — quick & lightweight
        fast = ticker.fast_info
        info = {
            "last_price": getattr(fast, "last_price", None),
            "open": getattr(fast, "open", None),
            "day_high": getattr(fast, "day_high", None),
            "day_low": getattr(fast, "day_low", None),
            "previous_close": getattr(fast, "previous_close", None),
            "fifty_day_average": getattr(fast, "fifty_day_average", None),
            "two_hundred_day_average": getattr(fast, "two_hundred_day_average", None),
            "year_high": getattr(fast, "year_high", None),
            "year_low": getattr(fast, "year_low", None),
            "currency": getattr(fast, "currency", None),
        }
    except Exception as e:
        log.warning("fast_info fail for %s: %s", symbol, e)

    price = info.get("last_price") or 0
    prev = info.get("previous_close") or 0
    change_pct = ((price - prev) / prev * 100.0) if prev else 0.0

    with db.connect() as conn:
        db.insert_api_quote(
            conn,
            source="yahoo",
            symbol=symbol,
            price=float(price or 0),
            open_24h=float(info.get("open") or 0),
            high_24h=float(info.get("day_high") or 0),
            low_24h=float(info.get("day_low") or 0),
            prev_close=float(prev or 0),
            change_pct=float(change_pct),
            raw=info,
        )
    log.info("[Yahoo] %s price=%s (Δ %.3f%%)", symbol, price, change_pct)
    return info


def fetch_history(symbol: str, interval: str, period: str,
                  source: str = "yahoo") -> int:
    """โหลด OHLC จาก Yahoo แล้วบันทึก ohlc table"""
    df = yf.download(symbol, period=period, interval=interval,
                     auto_adjust=False, progress=False, threads=False)
    if df is None or df.empty:
        log.warning("[Yahoo] %s %s/%s empty", symbol, interval, period)
        return 0

    # yfinance อาจคืน MultiIndex columns ถ้าดึงหลาย symbol — แต่นี่ดึงตัวเดียว
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns={
        "Open": "open", "High": "high", "Low": "low",
        "Close": "close", "Adj Close": "adj_close", "Volume": "volume",
    })

    tf = TF_MAP.get(interval, interval)
    with db.connect() as conn:
        n = db.insert_ohlc_bulk(conn, df, symbol=symbol, timeframe=tf, source=source)
    log.info("[Yahoo] %s %s (%s): เก็บ %d bars", symbol, tf, period, n)
    return n


def fetch_all_history(symbol: str = None) -> dict:
    """ดึง OHLC ทุก interval/period ที่กำหนดใน config"""
    symbol = symbol or CONFIG.yahoo_primary
    results = {}
    for interval, period in CONFIG.yahoo_history:
        try:
            results[f"{interval}/{period}"] = fetch_history(symbol, interval, period)
            time.sleep(0.5)  # อ่อนน้อม Yahoo
        except Exception as e:
            log.error("fetch_history(%s,%s,%s) failed: %s", symbol, interval, period, e)
            results[f"{interval}/{period}"] = 0
    return results


def fetch_related_markets() -> dict:
    """ดึง quote ของ market ที่ correlate กับทอง (DXY, US10Y, GC=F, ฯลฯ)"""
    out = {}
    for ysymbol, label in CONFIG.yahoo_related.items():
        try:
            info = fetch_quote(ysymbol)
            out[label] = info.get("last_price")
            time.sleep(0.3)
        except Exception as e:
            log.error("related %s fail: %s", ysymbol, e)
    return out


def fetch_related_history(period: str = "60d", interval: str = "1h") -> dict:
    """ดึง OHLC ของทุก related market"""
    out = {}
    for ysymbol, label in CONFIG.yahoo_related.items():
        try:
            out[label] = fetch_history(ysymbol, interval, period)
            time.sleep(0.3)
        except Exception as e:
            log.error("related history %s fail: %s", ysymbol, e)
    return out


def fetch_news(symbol: str = None) -> int:
    """ดึงข่าวจาก Yahoo Finance ที่เกี่ยวกับ symbol"""
    symbol = symbol or CONFIG.yahoo_primary
    try:
        items = yf.Ticker(symbol).news or []
    except Exception as e:
        log.error("fetch_news fail: %s", e)
        return 0

    inserted = 0
    with db.connect() as conn:
        for it in items:
            # yfinance รูปแบบใหม่: {"content":{"title":..., "summary":..., "pubDate":..., "canonicalUrl":{"url":...}}}
            content = it.get("content", it)  # fallback ถ้าเป็น flat
            title = content.get("title") or it.get("title", "")
            summary = content.get("summary") or it.get("summary", "")
            pub = content.get("pubDate") or it.get("providerPublishTime", 0)
            url_data = content.get("canonicalUrl") or {}
            url = url_data.get("url") if isinstance(url_data, dict) else it.get("link", "")

            try:
                if isinstance(pub, str):
                    ts = int(datetime.fromisoformat(pub.replace("Z", "+00:00")).timestamp())
                else:
                    ts = int(pub or 0)
            except Exception:
                ts = int(time.time())

            db.insert_news(
                conn, source="yahoo_news", event_time=ts,
                headline=title, summary=summary,
                category=content.get("contentType", ""),
                related=symbol, url=url, raw=it,
            )
            inserted += 1
    log.info("[Yahoo News] %s: บันทึก %d ข่าว", symbol, inserted)
    return inserted


def fetch_tick_snapshot(symbol: str = None) -> Optional[dict]:
    """บันทึก tick (Yahoo ไม่มี bid/ask realtime — ใช้ last price)"""
    symbol = symbol or CONFIG.yahoo_primary
    try:
        fast = yf.Ticker(symbol).fast_info
        price = float(getattr(fast, "last_price", 0) or 0)
        if not price:
            return None
        now = datetime.now(timezone.utc)
        ts = int(now.timestamp())
        ts_ms = int(now.timestamp() * 1000)
        with db.connect() as conn:
            db.insert_tick(conn, symbol=symbol, ts=ts, ts_ms=ts_ms,
                           last=price, source="yahoo")
        return {"price": price, "ts": ts}
    except Exception as e:
        log.error("tick snapshot fail: %s", e)
        return None
