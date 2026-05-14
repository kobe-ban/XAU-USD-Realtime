"""SQLite database — schema + helpers"""
from __future__ import annotations
import sqlite3
import json
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional

import pandas as pd

from .config import CONFIG


SCHEMA = """
CREATE TABLE IF NOT EXISTS ticks (
    ts          INTEGER NOT NULL,
    ts_ms       INTEGER NOT NULL,
    symbol      TEXT    NOT NULL,
    bid         REAL,
    ask         REAL,
    last        REAL,
    volume      INTEGER,
    spread      REAL,
    source      TEXT    NOT NULL DEFAULT 'yahoo',
    PRIMARY KEY (ts_ms, symbol, source)
);
CREATE INDEX IF NOT EXISTS idx_ticks_ts ON ticks(ts);

CREATE TABLE IF NOT EXISTS ohlc (
    ts          INTEGER NOT NULL,
    symbol      TEXT    NOT NULL,
    timeframe   TEXT    NOT NULL,
    open        REAL,
    high        REAL,
    low         REAL,
    close       REAL,
    adj_close   REAL,
    volume      INTEGER,
    source      TEXT    NOT NULL DEFAULT 'yahoo',
    PRIMARY KEY (symbol, timeframe, ts, source)
);
CREATE INDEX IF NOT EXISTS idx_ohlc_sym_tf_ts ON ohlc(symbol, timeframe, ts);

CREATE TABLE IF NOT EXISTS api_quotes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    fetched_at  INTEGER NOT NULL,
    source      TEXT    NOT NULL,
    symbol      TEXT    NOT NULL,
    price       REAL,
    bid         REAL,
    ask         REAL,
    open_24h    REAL,
    high_24h    REAL,
    low_24h     REAL,
    prev_close  REAL,
    change_pct  REAL,
    raw_json    TEXT
);
CREATE INDEX IF NOT EXISTS idx_apiq_src_ts ON api_quotes(source, fetched_at);

CREATE TABLE IF NOT EXISTS indicators (
    ts          INTEGER NOT NULL,
    symbol      TEXT    NOT NULL,
    timeframe   TEXT    NOT NULL,
    rsi14       REAL,
    ma20        REAL,
    ma50        REAL,
    ma200       REAL,
    ema20       REAL,
    ema50       REAL,
    macd        REAL,
    macd_signal REAL,
    macd_hist   REAL,
    bb_upper    REAL,
    bb_middle   REAL,
    bb_lower    REAL,
    atr14       REAL,
    stoch_k     REAL,
    stoch_d     REAL,
    adx14       REAL,
    PRIMARY KEY (symbol, timeframe, ts)
);

CREATE TABLE IF NOT EXISTS news (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    fetched_at  INTEGER NOT NULL,
    source      TEXT    NOT NULL,
    event_time  INTEGER,
    headline    TEXT,
    summary     TEXT,
    category    TEXT,
    related     TEXT,
    url         TEXT,
    raw_json    TEXT,
    UNIQUE (source, event_time, headline)
);
CREATE INDEX IF NOT EXISTS idx_news_time ON news(event_time);

CREATE TABLE IF NOT EXISTS run_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          INTEGER NOT NULL,
    level       TEXT,
    source      TEXT,
    message     TEXT
);
"""


def _now_ts() -> int:
    return int(datetime.now(timezone.utc).timestamp())


@contextmanager
def connect(db_path: Optional[Path] = None):
    """context manager — เปิด-ปิด connection อัตโนมัติ"""
    path = db_path or CONFIG.db_path
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Optional[Path] = None) -> None:
    """สร้าง schema (idempotent)"""
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)


# ---------- Insert helpers ---------- #

def insert_tick(conn: sqlite3.Connection, *, symbol: str, ts: int, ts_ms: int,
                bid: float = 0.0, ask: float = 0.0, last: float = 0.0,
                volume: int = 0, source: str = "yahoo") -> None:
    spread = (ask - bid) if (bid and ask) else 0.0
    conn.execute(
        "INSERT OR REPLACE INTO ticks(ts,ts_ms,symbol,bid,ask,last,volume,spread,source) "
        "VALUES(?,?,?,?,?,?,?,?,?)",
        (ts, ts_ms, symbol, bid, ask, last, volume, spread, source),
    )


def insert_ohlc_bulk(conn: sqlite3.Connection, df: pd.DataFrame, *,
                     symbol: str, timeframe: str, source: str = "yahoo") -> int:
    """รับ DataFrame ที่มีคอลัมน์ Open/High/Low/Close/Volume และ index เป็น datetime"""
    if df.empty:
        return 0
    df = df.copy()
    # normalize column names
    df.columns = [c.lower() if isinstance(c, str) else c for c in df.columns]
    rows = []
    for ts_idx, row in df.iterrows():
        try:
            ts = int(pd.Timestamp(ts_idx).tz_convert("UTC").timestamp()) \
                if pd.Timestamp(ts_idx).tzinfo else int(pd.Timestamp(ts_idx, tz="UTC").timestamp())
        except Exception:
            ts = int(pd.Timestamp(ts_idx).timestamp())
        rows.append((
            ts, symbol, timeframe,
            float(row.get("open", 0) or 0),
            float(row.get("high", 0) or 0),
            float(row.get("low", 0) or 0),
            float(row.get("close", 0) or 0),
            float(row.get("adj close", row.get("adj_close", row.get("close", 0))) or 0),
            int(row.get("volume", 0) or 0),
            source,
        ))
    conn.executemany(
        "INSERT OR REPLACE INTO ohlc(ts,symbol,timeframe,open,high,low,close,"
        "adj_close,volume,source) VALUES(?,?,?,?,?,?,?,?,?,?)",
        rows,
    )
    return len(rows)


def insert_api_quote(conn: sqlite3.Connection, *, source: str, symbol: str,
                     price: float = 0.0, bid: float = 0.0, ask: float = 0.0,
                     open_24h: float = 0.0, high_24h: float = 0.0, low_24h: float = 0.0,
                     prev_close: float = 0.0, change_pct: float = 0.0,
                     raw: dict | str | None = None) -> None:
    raw_json = raw if isinstance(raw, str) else json.dumps(raw, default=str)
    conn.execute(
        "INSERT INTO api_quotes(fetched_at,source,symbol,price,bid,ask,open_24h,"
        "high_24h,low_24h,prev_close,change_pct,raw_json) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (_now_ts(), source, symbol, price, bid, ask, open_24h, high_24h,
         low_24h, prev_close, change_pct, raw_json),
    )


def insert_indicators_bulk(conn: sqlite3.Connection, df: pd.DataFrame, *,
                           symbol: str, timeframe: str) -> int:
    if df.empty:
        return 0
    rows = []
    cols = ["rsi14", "ma20", "ma50", "ma200", "ema20", "ema50",
            "macd", "macd_signal", "macd_hist",
            "bb_upper", "bb_middle", "bb_lower",
            "atr14", "stoch_k", "stoch_d", "adx14"]
    for ts_idx, row in df.iterrows():
        try:
            ts = int(pd.Timestamp(ts_idx).tz_convert("UTC").timestamp()) \
                if pd.Timestamp(ts_idx).tzinfo else int(pd.Timestamp(ts_idx, tz="UTC").timestamp())
        except Exception:
            ts = int(pd.Timestamp(ts_idx).timestamp())
        vals = [ts, symbol, timeframe]
        for c in cols:
            v = row.get(c)
            vals.append(None if pd.isna(v) else float(v))
        rows.append(tuple(vals))
    placeholders = ",".join(["?"] * (3 + len(cols)))
    conn.executemany(
        f"INSERT OR REPLACE INTO indicators(ts,symbol,timeframe,{','.join(cols)}) "
        f"VALUES({placeholders})",
        rows,
    )
    return len(rows)


def insert_news(conn: sqlite3.Connection, *, source: str, event_time: int,
                headline: str, summary: str = "", category: str = "",
                related: str = "", url: str = "", raw: dict | None = None) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO news(fetched_at,source,event_time,headline,summary,"
        "category,related,url,raw_json) VALUES(?,?,?,?,?,?,?,?,?)",
        (_now_ts(), source, event_time, headline, summary, category,
         related, url, json.dumps(raw, default=str) if raw else None),
    )


def log(conn: sqlite3.Connection, *, level: str, source: str, message: str) -> None:
    conn.execute(
        "INSERT INTO run_log(ts,level,source,message) VALUES(?,?,?,?)",
        (_now_ts(), level, source, message),
    )


# ---------- Read helpers ---------- #

def read_ohlc(symbol: str, timeframe: str, *, source: str = "yahoo",
              limit: int = 1000, db_path: Optional[Path] = None) -> pd.DataFrame:
    with connect(db_path) as conn:
        df = pd.read_sql_query(
            "SELECT datetime(ts,'unixepoch') AS time, open, high, low, close, "
            "adj_close, volume FROM ohlc WHERE symbol=? AND timeframe=? AND source=? "
            "ORDER BY ts DESC LIMIT ?",
            conn, params=(symbol, timeframe, source, limit),
        )
    df["time"] = pd.to_datetime(df["time"])
    return df.set_index("time").sort_index()
