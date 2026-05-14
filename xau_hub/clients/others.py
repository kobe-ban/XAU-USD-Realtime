"""API clients อื่นๆ — ต้องใส่ API key ใน .env

   - TwelveData     (https://twelvedata.com — ฟรี 800 req/day)
   - MetalPriceAPI  (https://metalpriceapi.com)
   - GoldAPI        (https://www.goldapi.io)
   - Alpha Vantage  (https://www.alphavantage.co)
   - Finnhub        (https://finnhub.io)
"""
from __future__ import annotations
import logging
import time
from datetime import datetime, timezone
from typing import Optional

import pandas as pd
import requests

from ..config import CONFIG
from .. import database as db

log = logging.getLogger(__name__)


def _get_json(url: str, headers: Optional[dict] = None) -> Optional[dict]:
    try:
        r = requests.get(url, headers=headers or {}, timeout=CONFIG.http_timeout)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        log.error("HTTP %s fail: %s", url.split("?")[0], e)
        return None


# ---------- TwelveData ---------- #

def twelvedata_quote() -> Optional[dict]:
    if not CONFIG.twelvedata_key:
        log.warning("twelvedata: ไม่มี API key — ข้าม")
        return None
    url = f"https://api.twelvedata.com/quote?symbol=XAU/USD&apikey={CONFIG.twelvedata_key}"
    j = _get_json(url)
    if not j or "close" not in j:
        return None
    with db.connect() as conn:
        db.insert_api_quote(
            conn, source="twelvedata", symbol="XAU/USD",
            price=float(j.get("close", 0) or 0),
            bid=float(j.get("bid", 0) or 0),
            ask=float(j.get("ask", 0) or 0),
            open_24h=float(j.get("open", 0) or 0),
            high_24h=float(j.get("high", 0) or 0),
            low_24h=float(j.get("low", 0) or 0),
            prev_close=float(j.get("previous_close", 0) or 0),
            change_pct=float(j.get("percent_change", 0) or 0),
            raw=j,
        )
    log.info("[TwelveData] XAU/USD = %s", j.get("close"))
    return j


def twelvedata_history(interval: str = "1h", outputsize: int = 500) -> int:
    if not CONFIG.twelvedata_key:
        return 0
    url = (f"https://api.twelvedata.com/time_series?symbol=XAU/USD"
           f"&interval={interval}&outputsize={outputsize}&apikey={CONFIG.twelvedata_key}")
    j = _get_json(url)
    if not j or "values" not in j:
        return 0
    rows = j["values"]
    df = pd.DataFrame(rows)
    df["datetime"] = pd.to_datetime(df["datetime"])
    df = df.set_index("datetime")
    for col in ("open", "high", "low", "close", "volume"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    tf_map = {"1min": "M1", "5min": "M5", "15min": "M15", "30min": "M30",
              "1h": "H1", "4h": "H4", "1day": "D1"}
    tf = tf_map.get(interval, interval)
    with db.connect() as conn:
        n = db.insert_ohlc_bulk(conn, df, symbol="XAU/USD", timeframe=tf, source="twelvedata")
    log.info("[TwelveData] %s: เก็บ %d bars", tf, n)
    return n


# ---------- MetalPriceAPI ---------- #

def metalprice_quote() -> Optional[dict]:
    if not CONFIG.metalprice_key:
        log.warning("metalprice: ไม่มี key — ข้าม")
        return None
    url = (f"https://api.metalpriceapi.com/v1/latest"
           f"?api_key={CONFIG.metalprice_key}&base=USD&currencies=XAU")
    j = _get_json(url)
    if not j:
        return None
    rates = j.get("rates", {})
    xau_per_usd = rates.get("XAU") or 0
    usd_per_xau = rates.get("USDXAU") or 0
    price = usd_per_xau or (1 / xau_per_usd if xau_per_usd else 0)
    with db.connect() as conn:
        db.insert_api_quote(
            conn, source="metalpriceapi", symbol="XAU/USD",
            price=float(price), raw=j,
        )
    log.info("[MetalPriceAPI] XAU/USD = %s", price)
    return j


# ---------- Gold-API.com ---------- #

def goldapi_quote() -> Optional[dict]:
    if not CONFIG.goldapi_key:
        log.warning("goldapi: ไม่มี key — ข้าม")
        return None
    url = "https://www.goldapi.io/api/XAU/USD"
    j = _get_json(url, headers={"x-access-token": CONFIG.goldapi_key})
    if not j or "price" not in j:
        return None
    with db.connect() as conn:
        db.insert_api_quote(
            conn, source="goldapi", symbol="XAU/USD",
            price=float(j.get("price", 0) or 0),
            bid=float(j.get("bid", 0) or 0),
            ask=float(j.get("ask", 0) or 0),
            open_24h=float(j.get("open_price", 0) or 0),
            high_24h=float(j.get("high_price", 0) or 0),
            low_24h=float(j.get("low_price", 0) or 0),
            prev_close=float(j.get("prev_close_price", 0) or 0),
            change_pct=float(j.get("ch_percent", 0) or 0),
            raw=j,
        )
    log.info("[GoldAPI] XAU/USD = %s", j.get("price"))
    return j


# ---------- Alpha Vantage ---------- #

def alphavantage_quote() -> Optional[dict]:
    url = (f"https://www.alphavantage.co/query?function=CURRENCY_EXCHANGE_RATE"
           f"&from_currency=XAU&to_currency=USD&apikey={CONFIG.alphavantage_key}")
    j = _get_json(url)
    if not j:
        return None
    inner = j.get("Realtime Currency Exchange Rate", {})
    if not inner:
        log.warning("alphavantage: response เปล่า — อาจชน rate limit")
        return None
    price = float(inner.get("5. Exchange Rate", 0) or 0)
    bid = float(inner.get("8. Bid Price", 0) or 0)
    ask = float(inner.get("9. Ask Price", 0) or 0)
    with db.connect() as conn:
        db.insert_api_quote(
            conn, source="alphavantage", symbol="XAU/USD",
            price=price, bid=bid, ask=ask, raw=j,
        )
    log.info("[AlphaVantage] XAU/USD = %s", price)
    return j


def alphavantage_fx_daily() -> int:
    """โหลด FX daily history แล้ว parse เป็น OHLC"""
    url = (f"https://www.alphavantage.co/query?function=FX_DAILY"
           f"&from_symbol=XAU&to_symbol=USD&outputsize=full"
           f"&apikey={CONFIG.alphavantage_key}")
    j = _get_json(url)
    if not j:
        return 0
    series = j.get("Time Series FX (Daily)", {})
    if not series:
        return 0
    df = pd.DataFrame.from_dict(series, orient="index")
    df.index = pd.to_datetime(df.index)
    df = df.rename(columns={
        "1. open": "open", "2. high": "high", "3. low": "low", "4. close": "close",
    })
    for c in ("open", "high", "low", "close"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["volume"] = 0
    with db.connect() as conn:
        n = db.insert_ohlc_bulk(conn, df, symbol="XAU/USD", timeframe="D1",
                                 source="alphavantage")
    log.info("[AlphaVantage] FX_DAILY: เก็บ %d bars", n)
    return n


# ---------- Finnhub ---------- #

def finnhub_quote() -> Optional[dict]:
    if not CONFIG.finnhub_key:
        log.warning("finnhub: ไม่มี key — ข้าม")
        return None
    url = f"https://finnhub.io/api/v1/quote?symbol=OANDA:XAU_USD&token={CONFIG.finnhub_key}"
    j = _get_json(url)
    if not j or "c" not in j:
        return None
    with db.connect() as conn:
        db.insert_api_quote(
            conn, source="finnhub", symbol="OANDA:XAU_USD",
            price=float(j.get("c", 0) or 0),
            open_24h=float(j.get("o", 0) or 0),
            high_24h=float(j.get("h", 0) or 0),
            low_24h=float(j.get("l", 0) or 0),
            prev_close=float(j.get("pc", 0) or 0),
            change_pct=float(j.get("dp", 0) or 0),
            raw=j,
        )
    log.info("[Finnhub] OANDA:XAU_USD = %s", j.get("c"))
    return j


def finnhub_candle(resolution: str = "60", days_back: int = 30) -> int:
    if not CONFIG.finnhub_key:
        return 0
    now = int(datetime.now(timezone.utc).timestamp())
    frm = now - days_back * 86400
    url = (f"https://finnhub.io/api/v1/forex/candle?symbol=OANDA:XAU_USD"
           f"&resolution={resolution}&from={frm}&to={now}&token={CONFIG.finnhub_key}")
    j = _get_json(url)
    if not j or j.get("s") != "ok":
        return 0
    df = pd.DataFrame({
        "open": j["o"], "high": j["h"], "low": j["l"],
        "close": j["c"], "volume": j["v"],
    }, index=pd.to_datetime(j["t"], unit="s"))
    tf_map = {"1": "M1", "5": "M5", "15": "M15", "30": "M30",
              "60": "H1", "D": "D1", "W": "W1", "M": "MN1"}
    tf = tf_map.get(resolution, resolution)
    with db.connect() as conn:
        n = db.insert_ohlc_bulk(conn, df, symbol="OANDA:XAU_USD",
                                 timeframe=tf, source="finnhub")
    log.info("[Finnhub] candle %s: เก็บ %d bars", tf, n)
    return n


def finnhub_news() -> int:
    if not CONFIG.finnhub_key:
        return 0
    url = f"https://finnhub.io/api/v1/news?category=forex&token={CONFIG.finnhub_key}"
    j = _get_json(url)
    if not j or not isinstance(j, list):
        return 0
    inserted = 0
    keywords = ("gold", "xau", "dollar", "fed", "fomc")
    with db.connect() as conn:
        for item in j[:100]:
            headline = (item.get("headline") or "").lower()
            related = (item.get("related") or "")
            if not any(k in headline for k in keywords) and "XAU" not in related:
                continue
            db.insert_news(
                conn, source="finnhub", event_time=int(item.get("datetime", 0)),
                headline=item.get("headline", ""), summary=item.get("summary", ""),
                category=item.get("category", ""), related=related,
                url=item.get("url", ""), raw=item,
            )
            inserted += 1
    log.info("[Finnhub] news: บันทึก %d ข่าว", inserted)
    return inserted


# ---------- Dispatcher ---------- #

def collect_all_quotes(verbose: bool = True) -> dict:
    """รัน quote ของทุก API ที่มี key"""
    results = {}
    for name, fn in [
        ("twelvedata", twelvedata_quote),
        ("metalpriceapi", metalprice_quote),
        ("goldapi", goldapi_quote),
        ("alphavantage", alphavantage_quote),
        ("finnhub", finnhub_quote),
    ]:
        try:
            results[name] = fn()
            time.sleep(0.5)
        except Exception as e:
            log.error("%s failed: %s", name, e)
            results[name] = None
    return results
