//+------------------------------------------------------------------+
//|                                                 APIClients.mqh |
//|     HTTP clients สำหรับดึงข้อมูล XAU/USD จาก external API        |
//|                                                                  |
//|  URL ทั้งหมดต้องเพิ่มใน Tools > Options > Expert Advisors        |
//|  > Allow WebRequest for listed URLs                              |
//+------------------------------------------------------------------+
#property copyright "XAU Data Hub"
#property strict

#ifndef __XAUDATAHUB_APICLIENTS_MQH__
#define __XAUDATAHUB_APICLIENTS_MQH__

#include "Config.mqh"
#include "Database.mqh"
#include "JsonParser.mqh"

//+------------------------------------------------------------------+
//| Wrapper ของ WebRequest - GET request                             |
//+------------------------------------------------------------------+
bool HTTP_GET(const string url, string &response)
  {
   string headers = "User-Agent: XAUDataHub/1.0\r\nAccept: application/json\r\n";
   char post[];
   char result[];
   string result_headers;

   ResetLastError();
   int code = WebRequest("GET", url, headers, WEB_TIMEOUT_MS, post, result, result_headers);
   if(code == -1)
     {
      int err = GetLastError();
      PrintFormat("[HTTP] ❌ WebRequest fail err=%d url=%s", err, url);
      if(err == 4014)
         Print("    --> ต้องเพิ่ม URL ใน Tools > Options > Expert Advisors > Allow WebRequest");
      response = "";
      return false;
     }
   if(code < 200 || code >= 300)
     {
      response = CharArrayToString(result, 0, WHOLE_ARRAY, CP_UTF8);
      PrintFormat("[HTTP] ⚠ HTTP %d url=%s body_len=%d", code, url, ArraySize(result));
      return false;
     }
   response = CharArrayToString(result, 0, WHOLE_ARRAY, CP_UTF8);
   return true;
  }

//+------------------------------------------------------------------+
//| 1) Yahoo Finance — ฟรี ไม่ต้อง key                                |
//|    https://query1.finance.yahoo.com/v8/finance/chart/XAUUSD=X    |
//+------------------------------------------------------------------+
bool API_Yahoo_Quote()
  {
   string url = "https://query1.finance.yahoo.com/v8/finance/chart/XAUUSD=X?interval=1m&range=1d";
   string body;
   if(!HTTP_GET(url, body)) return false;

   double price = JsonGetDouble(body, "regularMarketPrice");
   double prev  = JsonGetDouble(body, "chartPreviousClose");
   double dayHi = JsonGetDouble(body, "regularMarketDayHigh");
   double dayLo = JsonGetDouble(body, "regularMarketDayLow");
   double open  = JsonGetDouble(body, "regularMarketOpen");
   double change_pct = (prev > 0) ? ((price - prev) / prev) * 100.0 : 0.0;

   return DB_InsertAPIQuote("yahoo", "XAUUSD", price, 0, 0,
                            open, dayHi, dayLo, prev, change_pct, body);
  }

//+------------------------------------------------------------------+
//| ดึง OHLC ย้อนหลังจาก Yahoo (1m up to 7d, 1h up to 2y, 1d unlimited)|
//+------------------------------------------------------------------+
int API_Yahoo_Historical(const string interval, const string range)
  {
   string url = StringFormat(
      "https://query1.finance.yahoo.com/v8/finance/chart/XAUUSD=X?interval=%s&range=%s",
      interval, range);
   string body;
   if(!HTTP_GET(url, body)) return 0;

   // Yahoo format:
   //   "timestamp":[t1,t2,...]
   //   "indicators":{ "quote":[{"open":[...], "high":[...], "low":[...], "close":[...], "volume":[...]}] }
   string ts_arr[], op_arr[], hi_arr[], lo_arr[], cl_arr[], vo_arr[];
   int n = JsonGetArray(body, "timestamp", ts_arr);
   if(n == 0) { Print("[Yahoo] ไม่เจอ timestamp"); return 0; }

   // ดึง quote section
   string quote_section = JsonGetRaw(body, "quote");
   // quote_section คือ array — เอา element แรก
   string quote_items[];
   int qn = JsonGetArray(body, "quote", quote_items);
   if(qn == 0) return 0;
   string q0 = quote_items[0];

   JsonGetArray(q0, "open", op_arr);
   JsonGetArray(q0, "high", hi_arr);
   JsonGetArray(q0, "low", lo_arr);
   JsonGetArray(q0, "close", cl_arr);
   JsonGetArray(q0, "volume", vo_arr);

   // map interval -> tf string ที่ใช้ใน database
   string tf = interval;
   if(interval == "1m")  tf = "M1";
   else if(interval == "5m")  tf = "M5";
   else if(interval == "15m") tf = "M15";
   else if(interval == "30m") tf = "M30";
   else if(interval == "60m" || interval == "1h") tf = "H1";
   else if(interval == "1d")  tf = "D1";

   int inserted = 0;
   for(int i=0; i<n && i<ArraySize(cl_arr); i++)
     {
      datetime t = (datetime)StringToInteger(ts_arr[i]);
      if(cl_arr[i] == "null") continue;
      double o = (i<ArraySize(op_arr)) ? StringToDouble(op_arr[i]) : 0;
      double h = (i<ArraySize(hi_arr)) ? StringToDouble(hi_arr[i]) : 0;
      double l = (i<ArraySize(lo_arr)) ? StringToDouble(lo_arr[i]) : 0;
      double c = StringToDouble(cl_arr[i]);
      long   v = (i<ArraySize(vo_arr) && vo_arr[i] != "null") ? StringToInteger(vo_arr[i]) : 0;
      if(DB_InsertOHLC("XAUUSD", tf, t, o, h, l, c, v, 0, 0, "yahoo"))
         inserted++;
     }
   PrintFormat("[Yahoo] %s/%s: เก็บ %d bars", interval, range, inserted);
   return inserted;
  }

//+------------------------------------------------------------------+
//| 1b) Yahoo - quote ของ symbol ใดก็ได้ (สำหรับ related markets)    |
//|     XAUUSD=X = spot, GC=F = gold futures, SI=F = silver         |
//|     DX-Y.NYB = DXY (USD index), ^TNX = 10Y bond yield            |
//+------------------------------------------------------------------+
bool API_Yahoo_QuoteSymbol(const string ysymbol, const string store_symbol)
  {
   string url = StringFormat(
      "https://query1.finance.yahoo.com/v8/finance/chart/%s?interval=1m&range=1d",
      ysymbol);
   string body;
   if(!HTTP_GET(url, body)) return false;

   double price = JsonGetDouble(body, "regularMarketPrice");
   double prev  = JsonGetDouble(body, "chartPreviousClose");
   double dayHi = JsonGetDouble(body, "regularMarketDayHigh");
   double dayLo = JsonGetDouble(body, "regularMarketDayLow");
   double open  = JsonGetDouble(body, "regularMarketOpen");
   double change_pct = (prev > 0) ? ((price - prev) / prev) * 100.0 : 0.0;

   return DB_InsertAPIQuote("yahoo", store_symbol, price, 0, 0,
                            open, dayHi, dayLo, prev, change_pct, body);
  }

//+------------------------------------------------------------------+
//| ดึง quote ของ related markets ที่กระทบราคาทอง                    |
//|   - GC=F  : Gold Futures (COMEX)                                 |
//|   - SI=F  : Silver Futures                                       |
//|   - DX-Y.NYB : DXY (US Dollar Index)                             |
//|   - ^TNX  : 10-Year Treasury Yield                               |
//|   - CL=F  : Crude Oil (correlate)                                |
//+------------------------------------------------------------------+
void API_Yahoo_RelatedMarkets()
  {
   API_Yahoo_QuoteSymbol("GC=F", "GOLD_FUT");
   API_Yahoo_QuoteSymbol("SI=F", "SILVER_FUT");
   API_Yahoo_QuoteSymbol("DX-Y.NYB", "DXY");
   API_Yahoo_QuoteSymbol("%5ETNX", "US10Y");   // ^TNX url-encoded
   API_Yahoo_QuoteSymbol("CL=F", "CRUDE_OIL");
  }

//+------------------------------------------------------------------+
//| ดึง historical ทุก interval ของ Yahoo ที่ supported              |
//|   1m   : max 7d                                                  |
//|   2m,5m,15m,30m,90m : max 60d                                    |
//|   60m,1h: max 730d                                               |
//|   1d,5d,1wk,1mo,3mo : ไม่จำกัด                                   |
//+------------------------------------------------------------------+
void API_Yahoo_LoadAllHistory()
  {
   API_Yahoo_Historical("1m",  "7d");
   API_Yahoo_Historical("5m",  "60d");
   API_Yahoo_Historical("15m", "60d");
   API_Yahoo_Historical("30m", "60d");
   API_Yahoo_Historical("60m", "730d");
   API_Yahoo_Historical("1d",  "max");
   API_Yahoo_Historical("1wk", "max");
  }

//+------------------------------------------------------------------+
//| 2) TwelveData — ฟรี 800 req/day ต้อง register key                |
//+------------------------------------------------------------------+
bool API_TwelveData_Quote()
  {
   string url = StringFormat(
      "https://api.twelvedata.com/quote?symbol=XAU/USD&apikey=%s", API_KEY_TWELVEDATA);
   string body;
   if(!HTTP_GET(url, body)) return false;

   double price = JsonGetDouble(body, "close");
   double bid   = JsonGetDouble(body, "bid");
   double ask   = JsonGetDouble(body, "ask");
   double open  = JsonGetDouble(body, "open");
   double high  = JsonGetDouble(body, "high");
   double low   = JsonGetDouble(body, "low");
   double prev  = JsonGetDouble(body, "previous_close");
   double chg   = JsonGetDouble(body, "percent_change");
   return DB_InsertAPIQuote("twelvedata", "XAU/USD", price, bid, ask,
                            open, high, low, prev, chg, body);
  }

int API_TwelveData_TimeSeries(const string interval, int outputsize=500)
  {
   string url = StringFormat(
      "https://api.twelvedata.com/time_series?symbol=XAU/USD&interval=%s&outputsize=%d&apikey=%s",
      interval, outputsize, API_KEY_TWELVEDATA);
   string body;
   if(!HTTP_GET(url, body)) return 0;

   // ตอบกลับ: "values":[{datetime,open,high,low,close,volume}, ...]
   string items[];
   int n = JsonGetArray(body, "values", items);
   if(n == 0) { Print("[TwelveData] no values"); return 0; }

   string tf = interval;
   if(interval == "1min")   tf = "M1";
   else if(interval == "5min")   tf = "M5";
   else if(interval == "15min")  tf = "M15";
   else if(interval == "1h")     tf = "H1";
   else if(interval == "4h")     tf = "H4";
   else if(interval == "1day")   tf = "D1";

   int inserted = 0;
   for(int i=0; i<n; i++)
     {
      string dt = JsonGetString(items[i], "datetime");
      datetime t = StringToTime(dt);
      double o = JsonGetDouble(items[i], "open");
      double h = JsonGetDouble(items[i], "high");
      double l = JsonGetDouble(items[i], "low");
      double c = JsonGetDouble(items[i], "close");
      long   v = JsonGetLong(items[i], "volume");
      if(DB_InsertOHLC("XAU/USD", tf, t, o, h, l, c, v, 0, 0, "twelvedata"))
         inserted++;
     }
   PrintFormat("[TwelveData] %s: เก็บ %d bars", interval, inserted);
   return inserted;
  }

//+------------------------------------------------------------------+
//| 3) MetalPriceAPI                                                 |
//+------------------------------------------------------------------+
bool API_MetalPrice_Quote()
  {
   string url = StringFormat(
      "https://api.metalpriceapi.com/v1/latest?api_key=%s&base=USD&currencies=XAU",
      API_KEY_METALPRICEAPI);
   string body;
   if(!HTTP_GET(url, body)) return false;

   // ตอบกลับ: "rates":{"USDXAU":0.0005,"XAU":2050.5}
   // ราคาทอง 1oz = 1/USDXAU (ขึ้นกับว่า API ตอบยังไง)
   double xau_rate = JsonGetDouble(body, "XAU");
   double usd_xau  = JsonGetDouble(body, "USDXAU");
   double price = (xau_rate > 0) ? xau_rate : ((usd_xau > 0) ? 1.0 / usd_xau : 0);
   return DB_InsertAPIQuote("metalpriceapi", "XAU/USD", price, 0, 0, 0, 0, 0, 0, 0, body);
  }

//+------------------------------------------------------------------+
//| 4) Gold-API.com (goldapi.io)                                     |
//+------------------------------------------------------------------+
bool API_GoldAPI_Quote()
  {
   string url = "https://www.goldapi.io/api/XAU/USD";
   string headers = StringFormat("x-access-token: %s\r\nContent-Type: application/json\r\n",
                                 API_KEY_GOLDAPI);
   char post[]; char result[]; string rh;
   ResetLastError();
   int code = WebRequest("GET", url, headers, WEB_TIMEOUT_MS, post, result, rh);
   if(code != 200)
     {
      PrintFormat("[GoldAPI] ❌ code=%d err=%d", code, GetLastError());
      return false;
     }
   string body = CharArrayToString(result, 0, WHOLE_ARRAY, CP_UTF8);
   double price = JsonGetDouble(body, "price");
   double bid   = JsonGetDouble(body, "bid");
   double ask   = JsonGetDouble(body, "ask");
   double open  = JsonGetDouble(body, "open_price");
   double high  = JsonGetDouble(body, "high_price");
   double low   = JsonGetDouble(body, "low_price");
   double prev  = JsonGetDouble(body, "prev_close_price");
   double chg   = JsonGetDouble(body, "ch_percent");
   return DB_InsertAPIQuote("goldapi", "XAU/USD", price, bid, ask,
                            open, high, low, prev, chg, body);
  }

//+------------------------------------------------------------------+
//| 5) Alpha Vantage                                                 |
//+------------------------------------------------------------------+
bool API_AlphaVantage_Quote()
  {
   string url = StringFormat(
      "https://www.alphavantage.co/query?function=CURRENCY_EXCHANGE_RATE"
      "&from_currency=XAU&to_currency=USD&apikey=%s", API_KEY_ALPHAVANTAGE);
   string body;
   if(!HTTP_GET(url, body)) return false;

   double price = JsonGetDouble(body, "5. Exchange Rate");
   double bid   = JsonGetDouble(body, "8. Bid Price");
   double ask   = JsonGetDouble(body, "9. Ask Price");
   return DB_InsertAPIQuote("alphavantage", "XAU/USD", price, bid, ask,
                            0, 0, 0, 0, 0, body);
  }

int API_AlphaVantage_FX_Daily()
  {
   string url = StringFormat(
      "https://www.alphavantage.co/query?function=FX_DAILY"
      "&from_symbol=XAU&to_symbol=USD&outputsize=full&apikey=%s", API_KEY_ALPHAVANTAGE);
   string body;
   if(!HTTP_GET(url, body)) return 0;

   // Alpha Vantage format: "Time Series FX (Daily)":{ "2024-01-01":{"1. open":...}, ...}
   // ฟอร์แมตยากต่อการ parse ด้วย parser แบบง่าย - บันทึก raw เก็บไว้
   string safe = body;
   StringReplace(safe, "'", "''");
   string sql = StringFormat(
      "INSERT INTO api_quotes(fetched_at,source,symbol,price,bid,ask,open_24h,"
      "high_24h,low_24h,prev_close,change_pct,raw_json) "
      "VALUES(%I64d,'alphavantage_fx_daily','XAU/USD',0,0,0,0,0,0,0,0,'%s');",
      (long)TimeCurrent(), safe);
   DB_Exec(sql);
   Print("[AlphaVantage] เก็บ FX_DAILY raw JSON ลง api_quotes (ใช้ external tool parse ทีหลัง)");
   return 1;
  }

//+------------------------------------------------------------------+
//| 6) Finnhub                                                       |
//+------------------------------------------------------------------+
bool API_Finnhub_Quote()
  {
   string url = StringFormat(
      "https://finnhub.io/api/v1/quote?symbol=OANDA:XAU_USD&token=%s",
      API_KEY_FINNHUB);
   string body;
   if(!HTTP_GET(url, body)) return false;

   double price = JsonGetDouble(body, "c");  // current
   double high  = JsonGetDouble(body, "h");
   double low   = JsonGetDouble(body, "l");
   double open  = JsonGetDouble(body, "o");
   double prev  = JsonGetDouble(body, "pc");
   double chg_pct = JsonGetDouble(body, "dp");
   return DB_InsertAPIQuote("finnhub", "OANDA:XAU_USD", price, 0, 0,
                            open, high, low, prev, chg_pct, body);
  }

int API_Finnhub_Candle(const string resolution, int days_back=30)
  {
   datetime now = TimeCurrent();
   datetime from = now - days_back * 86400;
   string url = StringFormat(
      "https://finnhub.io/api/v1/forex/candle?symbol=OANDA:XAU_USD"
      "&resolution=%s&from=%I64d&to=%I64d&token=%s",
      resolution, (long)from, (long)now, API_KEY_FINNHUB);
   string body;
   if(!HTTP_GET(url, body)) return 0;

   string ts_arr[], op[], hi[], lo[], cl[], vo[];
   int n = JsonGetArray(body, "t", ts_arr);
   if(n == 0) return 0;
   JsonGetArray(body, "o", op);
   JsonGetArray(body, "h", hi);
   JsonGetArray(body, "l", lo);
   JsonGetArray(body, "c", cl);
   JsonGetArray(body, "v", vo);

   string tf = resolution;
   if(resolution == "1") tf = "M1";
   else if(resolution == "5") tf = "M5";
   else if(resolution == "15") tf = "M15";
   else if(resolution == "60") tf = "H1";
   else if(resolution == "D") tf = "D1";

   int inserted = 0;
   for(int i=0; i<n; i++)
     {
      datetime t = (datetime)StringToInteger(ts_arr[i]);
      double o = (i<ArraySize(op)) ? StringToDouble(op[i]) : 0;
      double h = (i<ArraySize(hi)) ? StringToDouble(hi[i]) : 0;
      double l = (i<ArraySize(lo)) ? StringToDouble(lo[i]) : 0;
      double c = (i<ArraySize(cl)) ? StringToDouble(cl[i]) : 0;
      long   v = (i<ArraySize(vo)) ? StringToInteger(vo[i]) : 0;
      if(DB_InsertOHLC("OANDA:XAU_USD", tf, t, o, h, l, c, v, 0, 0, "finnhub"))
         inserted++;
     }
   PrintFormat("[Finnhub] %s: เก็บ %d candles", resolution, inserted);
   return inserted;
  }

//+------------------------------------------------------------------+
//| รวมการดึง quote จากทุก API ใน function เดียว                     |
//+------------------------------------------------------------------+
void API_CollectAllQuotes()
  {
   PrintFormat("=== [%s] เริ่มดึง API quotes ===", TimeToString(TimeCurrent()));
   API_Yahoo_Quote();
   API_TwelveData_Quote();
   API_MetalPrice_Quote();
   API_GoldAPI_Quote();
   API_AlphaVantage_Quote();
   API_Finnhub_Quote();
   Print("=== เสร็จสิ้น ===");
  }

#endif // __XAUDATAHUB_APICLIENTS_MQH__
//+------------------------------------------------------------------+
