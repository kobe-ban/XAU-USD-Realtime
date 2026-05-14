//+------------------------------------------------------------------+
//|                                                    Database.mqh |
//|         SQLite wrapper สำหรับ XAU/USD Data Hub                   |
//+------------------------------------------------------------------+
#property copyright "XAU Data Hub"
#property strict

#ifndef __XAUDATAHUB_DB_MQH__
#define __XAUDATAHUB_DB_MQH__

#include "Config.mqh"

int g_db_handle = INVALID_HANDLE;

//+------------------------------------------------------------------+
//| เปิด/สร้าง database พร้อม schema                                 |
//+------------------------------------------------------------------+
bool DB_Open()
  {
   uint flags = DATABASE_OPEN_READWRITE | DATABASE_OPEN_CREATE;
   if(DB_COMMON_FOLDER) flags |= DATABASE_OPEN_COMMON;
   g_db_handle = DatabaseOpen(DB_FILENAME, flags);
   if(g_db_handle == INVALID_HANDLE)
     {
      PrintFormat("[DB] ❌ เปิด database ไม่ได้: %s (err=%d)", DB_FILENAME, GetLastError());
      return false;
     }
   PrintFormat("[DB] ✓ เปิด %s สำเร็จ (handle=%d)", DB_FILENAME, g_db_handle);
   return DB_EnsureSchema();
  }

void DB_Close()
  {
   if(g_db_handle != INVALID_HANDLE)
     {
      DatabaseClose(g_db_handle);
      g_db_handle = INVALID_HANDLE;
     }
  }

//+------------------------------------------------------------------+
//| รัน SQL แบบไม่คาดหวังผลลัพธ์                                     |
//+------------------------------------------------------------------+
bool DB_Exec(const string sql)
  {
   if(g_db_handle == INVALID_HANDLE) return false;
   if(!DatabaseExecute(g_db_handle, sql))
     {
      PrintFormat("[DB] ❌ SQL fail (err=%d): %s", GetLastError(), sql);
      return false;
     }
   return true;
  }

//+------------------------------------------------------------------+
//| สร้างตาราง                                                       |
//+------------------------------------------------------------------+
bool DB_EnsureSchema()
  {
   // tick data (real-time bid/ask)
   if(!DB_Exec(
      "CREATE TABLE IF NOT EXISTS ticks ("
      "  ts INTEGER NOT NULL,"
      "  ts_ms INTEGER NOT NULL,"
      "  symbol TEXT NOT NULL,"
      "  bid REAL,"
      "  ask REAL,"
      "  last REAL,"
      "  volume INTEGER,"
      "  spread REAL,"
      "  source TEXT NOT NULL DEFAULT 'broker',"
      "  PRIMARY KEY(ts_ms, symbol, source)"
      ");"
      )) return false;
   DB_Exec("CREATE INDEX IF NOT EXISTS idx_ticks_ts ON ticks(ts);");

   // OHLC ทุก timeframe
   if(!DB_Exec(
      "CREATE TABLE IF NOT EXISTS ohlc ("
      "  ts INTEGER NOT NULL,"
      "  symbol TEXT NOT NULL,"
      "  timeframe TEXT NOT NULL,"
      "  open REAL, high REAL, low REAL, close REAL,"
      "  tick_volume INTEGER,"
      "  real_volume INTEGER,"
      "  spread INTEGER,"
      "  source TEXT NOT NULL DEFAULT 'broker',"
      "  PRIMARY KEY(symbol, timeframe, ts, source)"
      ");"
      )) return false;
   DB_Exec("CREATE INDEX IF NOT EXISTS idx_ohlc_sym_tf_ts ON ohlc(symbol,timeframe,ts);");

   // ราคาที่ดึงจาก external API
   if(!DB_Exec(
      "CREATE TABLE IF NOT EXISTS api_quotes ("
      "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
      "  fetched_at INTEGER NOT NULL,"
      "  source TEXT NOT NULL,"
      "  symbol TEXT NOT NULL,"
      "  price REAL,"
      "  bid REAL, ask REAL,"
      "  open_24h REAL, high_24h REAL, low_24h REAL, prev_close REAL,"
      "  change_pct REAL,"
      "  raw_json TEXT"
      ");"
      )) return false;
   DB_Exec("CREATE INDEX IF NOT EXISTS idx_apiq_src_ts ON api_quotes(source,fetched_at);");

   // ข้อมูล indicators
   if(!DB_Exec(
      "CREATE TABLE IF NOT EXISTS indicators ("
      "  ts INTEGER NOT NULL,"
      "  symbol TEXT NOT NULL,"
      "  timeframe TEXT NOT NULL,"
      "  rsi14 REAL,"
      "  ma20 REAL, ma50 REAL, ma200 REAL,"
      "  ema20 REAL, ema50 REAL,"
      "  macd REAL, macd_signal REAL, macd_hist REAL,"
      "  bb_upper REAL, bb_middle REAL, bb_lower REAL,"
      "  atr14 REAL,"
      "  stoch_k REAL, stoch_d REAL,"
      "  PRIMARY KEY(symbol, timeframe, ts)"
      ");"
      )) return false;

   // ข่าว / economic events
   if(!DB_Exec(
      "CREATE TABLE IF NOT EXISTS news ("
      "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
      "  fetched_at INTEGER NOT NULL,"
      "  source TEXT NOT NULL,"
      "  event_time INTEGER,"
      "  headline TEXT,"
      "  category TEXT,"
      "  related TEXT,"
      "  url TEXT,"
      "  raw_json TEXT,"
      "  UNIQUE(source, event_time, headline)"
      ");"
      )) return false;
   DB_Exec("CREATE INDEX IF NOT EXISTS idx_news_time ON news(event_time);");

   // metadata / log
   if(!DB_Exec(
      "CREATE TABLE IF NOT EXISTS run_log ("
      "  id INTEGER PRIMARY KEY AUTOINCREMENT,"
      "  ts INTEGER NOT NULL,"
      "  level TEXT,"
      "  source TEXT,"
      "  message TEXT"
      ");"
      )) return false;

   Print("[DB] ✓ schema พร้อมใช้งาน");
   return true;
  }

//+------------------------------------------------------------------+
//| Insert helpers                                                   |
//+------------------------------------------------------------------+
bool DB_InsertTick(const string symbol, datetime ts, long ts_ms,
                   double bid, double ask, double last, long volume,
                   double spread, const string source="broker")
  {
   string sql = StringFormat(
      "INSERT OR REPLACE INTO ticks(ts,ts_ms,symbol,bid,ask,last,volume,spread,source) "
      "VALUES(%I64d,%I64d,'%s',%.5f,%.5f,%.5f,%I64d,%.5f,'%s');",
      (long)ts, ts_ms, symbol, bid, ask, last, volume, spread, source);
   return DB_Exec(sql);
  }

bool DB_InsertOHLC(const string symbol, const string timeframe, datetime ts,
                   double o, double h, double l, double c,
                   long tick_vol, long real_vol, int spread,
                   const string source="broker")
  {
   string sql = StringFormat(
      "INSERT OR REPLACE INTO ohlc(ts,symbol,timeframe,open,high,low,close,"
      "tick_volume,real_volume,spread,source) "
      "VALUES(%I64d,'%s','%s',%.5f,%.5f,%.5f,%.5f,%I64d,%I64d,%d,'%s');",
      (long)ts, symbol, timeframe, o, h, l, c, tick_vol, real_vol, spread, source);
   return DB_Exec(sql);
  }

bool DB_InsertAPIQuote(const string source, const string symbol, double price,
                      double bid, double ask, double o24, double h24, double l24,
                      double prev_close, double change_pct, const string raw_json)
  {
   string safe = raw_json;
   StringReplace(safe, "'", "''");
   string sql = StringFormat(
      "INSERT INTO api_quotes(fetched_at,source,symbol,price,bid,ask,open_24h,"
      "high_24h,low_24h,prev_close,change_pct,raw_json) "
      "VALUES(%I64d,'%s','%s',%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,%.5f,'%s');",
      (long)TimeCurrent(), source, symbol, price, bid, ask, o24, h24, l24,
      prev_close, change_pct, safe);
   return DB_Exec(sql);
  }

bool DB_InsertIndicator(const string symbol, const string tf, datetime ts,
                        double rsi14, double ma20, double ma50, double ma200,
                        double ema20, double ema50,
                        double macd, double macd_sig, double macd_hist,
                        double bb_u, double bb_m, double bb_l,
                        double atr14, double stk, double std)
  {
   string sql = StringFormat(
      "INSERT OR REPLACE INTO indicators(ts,symbol,timeframe,rsi14,ma20,ma50,ma200,"
      "ema20,ema50,macd,macd_signal,macd_hist,bb_upper,bb_middle,bb_lower,"
      "atr14,stoch_k,stoch_d) VALUES(%I64d,'%s','%s',%.5f,%.5f,%.5f,%.5f,"
      "%.5f,%.5f,%.6f,%.6f,%.6f,%.5f,%.5f,%.5f,%.5f,%.4f,%.4f);",
      (long)ts, symbol, tf, rsi14, ma20, ma50, ma200, ema20, ema50,
      macd, macd_sig, macd_hist, bb_u, bb_m, bb_l, atr14, stk, std);
   return DB_Exec(sql);
  }

bool DB_InsertNews(const string source, datetime event_time, const string headline,
                   const string category, const string related, const string url,
                   const string raw_json)
  {
   string h = headline, c = category, r = related, u = url, j = raw_json;
   StringReplace(h, "'", "''");
   StringReplace(c, "'", "''");
   StringReplace(r, "'", "''");
   StringReplace(u, "'", "''");
   StringReplace(j, "'", "''");
   string sql = StringFormat(
      "INSERT OR IGNORE INTO news(fetched_at,source,event_time,headline,category,"
      "related,url,raw_json) VALUES(%I64d,'%s',%I64d,'%s','%s','%s','%s','%s');",
      (long)TimeCurrent(), source, (long)event_time, h, c, r, u, j);
   return DB_Exec(sql);
  }

void DB_Log(const string level, const string source, const string msg)
  {
   string m = msg;
   StringReplace(m, "'", "''");
   string sql = StringFormat(
      "INSERT INTO run_log(ts,level,source,message) VALUES(%I64d,'%s','%s','%s');",
      (long)TimeCurrent(), level, source, m);
   DB_Exec(sql);
  }

//+------------------------------------------------------------------+
//| แปลง ENUM_TIMEFRAMES เป็น string                                 |
//+------------------------------------------------------------------+
string TF_ToString(ENUM_TIMEFRAMES tf)
  {
   switch(tf)
     {
      case PERIOD_M1:  return "M1";
      case PERIOD_M5:  return "M5";
      case PERIOD_M15: return "M15";
      case PERIOD_M30: return "M30";
      case PERIOD_H1:  return "H1";
      case PERIOD_H4:  return "H4";
      case PERIOD_D1:  return "D1";
      case PERIOD_W1:  return "W1";
      case PERIOD_MN1: return "MN1";
     }
   return EnumToString(tf);
  }

#endif // __XAUDATAHUB_DB_MQH__
//+------------------------------------------------------------------+
