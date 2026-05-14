//+------------------------------------------------------------------+
//|                                                  XAUDataHub.mq5 |
//|                                                                  |
//|      Expert Advisor หลัก: ดึงข้อมูล XAU/USD จากทุก source         |
//|      แล้วเก็บลง SQLite database แบบ real-time                     |
//|                                                                  |
//|   ขั้นตอนใช้งาน:                                                  |
//|   1) Copy โฟลเดอร์ MQL5 ทั้งหมดไปวางที่ MT5 Data Folder           |
//|   2) Compile ใน MetaEditor (F7)                                  |
//|   3) ใน MT5: Tools > Options > Expert Advisors                   |
//|      - ติ๊ก "Allow WebRequest for listed URL"                     |
//|      - เพิ่ม URL ตาม list ใน Config.mqh                           |
//|   4) Drag EA นี้ลง chart XAUUSD เปิด AutoTrading                 |
//+------------------------------------------------------------------+
#property copyright "XAU Data Hub"
#property version   "1.00"
#property strict

#include <XAUDataHub/Config.mqh>
#include <XAUDataHub/Database.mqh>
#include <XAUDataHub/JsonParser.mqh>
#include <XAUDataHub/BrokerCollector.mqh>
#include <XAUDataHub/APIClients.mqh>
#include <XAUDataHub/Indicators.mqh>
#include <XAUDataHub/News.mqh>

//--- Input parameters
input bool   InpLoadHistoryOnStart = true;   // โหลด historical ตอนเริ่ม
input bool   InpUseYahoo           = true;   // ใช้ Yahoo เป็นหลัก (ฟรี ไม่ต้อง key)
input bool   InpYahooRelatedMarkets = true;  // เก็บ DXY, US10Y, GC=F ฯลฯ ด้วย
input bool   InpUseTwelveData      = false;  // เปิดเมื่อใส่ API key แล้ว
input bool   InpUseMetalPriceAPI   = false;
input bool   InpUseGoldAPI         = false;
input bool   InpUseAlphaVantage    = false;
input bool   InpUseFinnhub         = false;
input bool   InpCollectIndicators  = true;
input bool   InpCollectNews        = true;
input int    InpRealtimeIntervalSec = INTERVAL_REALTIME_SEC;
input int    InpAPIIntervalSec      = INTERVAL_API_QUOTE_SEC;
input int    InpOHLCIntervalSec     = INTERVAL_OHLC_SEC;
input int    InpNewsIntervalSec     = INTERVAL_NEWS_SEC;

//--- Global state
string g_symbol;
datetime g_last_realtime = 0;
datetime g_last_api      = 0;
datetime g_last_ohlc     = 0;
datetime g_last_indi     = 0;
datetime g_last_news     = 0;

//+------------------------------------------------------------------+
//| Expert initialization                                            |
//+------------------------------------------------------------------+
int OnInit()
  {
   Print("===== XAU Data Hub เริ่มทำงาน =====");

   if(!DB_Open())
     {
      Print("❌ เปิด database ไม่ได้ - หยุดทำงาน");
      return INIT_FAILED;
     }

   g_symbol = Broker_ResolveSymbol();
   DB_Log("INFO", "init", "EA started symbol=" + g_symbol);

   if(InpLoadHistoryOnStart)
     {
      Print("--- โหลด historical OHLC จาก broker ทุก timeframe ---");
      Broker_CollectAllTimeframes(g_symbol, true);

      if(InpUseYahoo)
        {
         Print("--- โหลด historical จาก Yahoo Finance (ทุก interval) ---");
         API_Yahoo_LoadAllHistory();
        }

      if(InpUseTwelveData)
        {
         API_TwelveData_TimeSeries("1min", 500);
         API_TwelveData_TimeSeries("1h", 500);
         API_TwelveData_TimeSeries("1day", 500);
        }

      if(InpUseFinnhub)
        {
         API_Finnhub_Candle("1", 7);
         API_Finnhub_Candle("60", 90);
         API_Finnhub_Candle("D", 365);
        }

      if(InpUseAlphaVantage)
         API_AlphaVantage_FX_Daily();

      if(InpCollectIndicators)
        {
         Print("--- คำนวณ indicators ครั้งแรก ---");
         Indicators_CollectAll(g_symbol, 200);
        }

      if(InpCollectNews)
         News_CollectAll();
     }

   //--- ตั้ง timer ละเอียดสุด (1 วินาที) เพื่อ control polling เอง
   EventSetTimer(1);

   Print("===== พร้อมเก็บข้อมูลแบบ real-time =====");
   return INIT_SUCCEEDED;
  }

//+------------------------------------------------------------------+
//| Expert deinitialization                                          |
//+------------------------------------------------------------------+
void OnDeinit(const int reason)
  {
   EventKillTimer();
   DB_Log("INFO", "deinit", "EA stopped reason=" + IntegerToString(reason));
   DB_Close();
   Print("===== XAU Data Hub หยุดทำงาน =====");
  }

//+------------------------------------------------------------------+
//| OnTick - เก็บ tick ทุกครั้งที่ราคาเปลี่ยน                          |
//+------------------------------------------------------------------+
void OnTick()
  {
   // เก็บ tick ทุก tick (real-time bid/ask)
   Broker_CollectTick(g_symbol);
  }

//+------------------------------------------------------------------+
//| OnTimer - หน้าที่หลายอย่างตาม interval                            |
//+------------------------------------------------------------------+
void OnTimer()
  {
   datetime now = TimeCurrent();

   //--- sync OHLC ล่าสุดจาก broker
   if(now - g_last_ohlc >= InpOHLCIntervalSec)
     {
      Broker_CollectAllTimeframes(g_symbol, false);
      g_last_ohlc = now;
     }

   //--- ดึง external API quotes
   if(now - g_last_api >= InpAPIIntervalSec)
     {
      if(InpUseYahoo)
        {
         API_Yahoo_Quote();
         if(InpYahooRelatedMarkets) API_Yahoo_RelatedMarkets();
        }
      if(InpUseTwelveData)    API_TwelveData_Quote();
      if(InpUseMetalPriceAPI) API_MetalPrice_Quote();
      if(InpUseGoldAPI)       API_GoldAPI_Quote();
      if(InpUseAlphaVantage)  API_AlphaVantage_Quote();
      if(InpUseFinnhub)       API_Finnhub_Quote();
      g_last_api = now;
     }

   //--- คำนวณ indicators ใหม่ทุก 5 นาที (แท่งใหม่ของ M5)
   if(InpCollectIndicators && now - g_last_indi >= 300)
     {
      Indicators_CollectAll(g_symbol, 50);  // 50 แท่งล่าสุดพอ
      g_last_indi = now;
     }

   //--- ข่าว
   if(InpCollectNews && now - g_last_news >= InpNewsIntervalSec)
     {
      News_CollectAll();
      g_last_news = now;
     }
  }

//+------------------------------------------------------------------+
