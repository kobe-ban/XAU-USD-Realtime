"""Technical indicators — คำนวณจาก OHLC ใน database"""
from __future__ import annotations
import logging
from typing import Iterable, Optional

import numpy as np
import pandas as pd

from . import database as db

log = logging.getLogger(__name__)


def _ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def _rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def _atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high, low, close = df["high"], df["low"], df["close"]
    prev_close = close.shift(1)
    tr = pd.concat([
        (high - low).abs(),
        (high - prev_close).abs(),
        (low - prev_close).abs(),
    ], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False).mean()


def _stoch(df: pd.DataFrame, k: int = 14, d: int = 3) -> tuple[pd.Series, pd.Series]:
    low_k = df["low"].rolling(k).min()
    high_k = df["high"].rolling(k).max()
    stoch_k = 100 * (df["close"] - low_k) / (high_k - low_k).replace(0, np.nan)
    stoch_d = stoch_k.rolling(d).mean()
    return stoch_k, stoch_d


def _adx(df: pd.DataFrame, period: int = 14) -> pd.Series:
    high, low, close = df["high"], df["low"], df["close"]
    up = high.diff()
    down = -low.diff()
    plus_dm = ((up > down) & (up > 0)).astype(float) * up
    minus_dm = ((down > up) & (down > 0)).astype(float) * down
    atr = _atr(df, period)
    plus_di = 100 * plus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr
    minus_di = 100 * minus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    return dx.ewm(alpha=1 / period, adjust=False).mean()


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """รับ DataFrame ที่มี Open/High/Low/Close → คืน DataFrame indicators
       columns: rsi14, ma20, ma50, ma200, ema20, ema50, macd*, bb_*, atr14, stoch_*, adx14
    """
    if df.empty:
        return pd.DataFrame()
    # normalize
    df = df.rename(columns=str.lower).copy()
    close = df["close"]

    out = pd.DataFrame(index=df.index)
    out["rsi14"] = _rsi(close, 14)
    out["ma20"] = close.rolling(20).mean()
    out["ma50"] = close.rolling(50).mean()
    out["ma200"] = close.rolling(200).mean()
    out["ema20"] = _ema(close, 20)
    out["ema50"] = _ema(close, 50)

    # MACD
    ema12 = _ema(close, 12)
    ema26 = _ema(close, 26)
    out["macd"] = ema12 - ema26
    out["macd_signal"] = _ema(out["macd"], 9)
    out["macd_hist"] = out["macd"] - out["macd_signal"]

    # Bollinger Bands (20, 2)
    ma20 = out["ma20"]
    std20 = close.rolling(20).std()
    out["bb_upper"] = ma20 + 2 * std20
    out["bb_middle"] = ma20
    out["bb_lower"] = ma20 - 2 * std20

    out["atr14"] = _atr(df, 14)
    stoch_k, stoch_d = _stoch(df, 14, 3)
    out["stoch_k"] = stoch_k
    out["stoch_d"] = stoch_d
    out["adx14"] = _adx(df, 14)

    return out


def compute_and_save(symbol: str, timeframe: str, *,
                    source: str = "yahoo", limit: int = 1000) -> int:
    """อ่าน OHLC จาก db → คำนวณ indicators → เขียนกลับลง table indicators"""
    ohlc = db.read_ohlc(symbol, timeframe, source=source, limit=limit)
    if ohlc.empty:
        log.warning("indicators: ไม่มี OHLC ของ %s %s", symbol, timeframe)
        return 0
    indi = compute_indicators(ohlc)
    if indi.empty:
        return 0
    with db.connect() as conn:
        n = db.insert_indicators_bulk(conn, indi, symbol=symbol, timeframe=timeframe)
    log.info("[Indicators] %s %s: เก็บ %d rows", symbol, timeframe, n)
    return n


def compute_all_timeframes(symbol: str, source: str = "yahoo",
                           timeframes: Iterable[str] = ("M1", "M5", "M15", "H1", "D1", "W1")) -> dict:
    return {tf: compute_and_save(symbol, tf, source=source) for tf in timeframes}
