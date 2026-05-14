//+------------------------------------------------------------------+
//|                                                      Config.mqh |
//|                  XAU/USD Data Hub - Global Configuration         |
//+------------------------------------------------------------------+
#property copyright "XAU Data Hub"
#property strict

#ifndef __XAUDATAHUB_CONFIG_MQH__
#define __XAUDATAHUB_CONFIG_MQH__

//--- API Keys (กรอก key ของคุณที่นี่)
#define API_KEY_TWELVEDATA       "demo"                 // https://twelvedata.com (free 800/day)
#define API_KEY_METALPRICEAPI    "YOUR_METALPRICE_KEY"  // https://metalpriceapi.com
#define API_KEY_GOLDAPI          "YOUR_GOLDAPI_KEY"     // https://www.goldapi.io
#define API_KEY_ALPHAVANTAGE     "demo"                 // https://www.alphavantage.co
#define API_KEY_FINNHUB          "YOUR_FINNHUB_KEY"     // https://finnhub.io

//--- ชื่อ Symbol XAU/USD ของ broker (อาจต่างกัน เช่น XAUUSD, GOLD, XAUUSD.m)
#define BROKER_GOLD_SYMBOL       "XAUUSD"

//--- Database settings
#define DB_FILENAME              "XAUUSD_DataHub.sqlite"
#define DB_COMMON_FOLDER         false   // false = MQL5/Files, true = Common/Files

//--- Polling intervals (วินาที)
#define INTERVAL_REALTIME_SEC    5       // ราคา bid/ask ทุก 5 วินาที
#define INTERVAL_API_QUOTE_SEC   60      // ดึงราคาจาก external API ทุก 1 นาที
#define INTERVAL_NEWS_SEC        900     // ข่าวทุก 15 นาที
#define INTERVAL_OHLC_SEC        60      // sync OHLC ทุก 1 นาที

//--- WebRequest timeout (ms)
#define WEB_TIMEOUT_MS           10000

//--- ขนาด history สูงสุดต่อ timeframe ที่จะดึงตอนเริ่ม EA
#define HIST_BARS_M1             5000
#define HIST_BARS_M5             5000
#define HIST_BARS_M15            5000
#define HIST_BARS_H1             5000
#define HIST_BARS_H4             3000
#define HIST_BARS_D1             2000

//--- รายการ timeframe ที่จะเก็บ
const ENUM_TIMEFRAMES TF_LIST[] = {PERIOD_M1, PERIOD_M5, PERIOD_M15, PERIOD_H1, PERIOD_H4, PERIOD_D1};
const int            TF_BARS[]  = {HIST_BARS_M1, HIST_BARS_M5, HIST_BARS_M15, HIST_BARS_H1, HIST_BARS_H4, HIST_BARS_D1};

//--- URLs ที่ต้องอนุญาตใน Tools > Options > Expert Advisors > "Allow WebRequest"
//  https://query1.finance.yahoo.com
//  https://api.twelvedata.com
//  https://api.metalpriceapi.com
//  https://www.goldapi.io
//  https://www.alphavantage.co
//  https://finnhub.io

#endif // __XAUDATAHUB_CONFIG_MQH__
//+------------------------------------------------------------------+
