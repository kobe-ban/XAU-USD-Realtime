//+------------------------------------------------------------------+
//|                                                   YahooOnly.mq5 |
//|     ดึงข้อมูล XAU/USD ครบทุกอย่างจาก Yahoo Finance อย่างเดียว    |
//|     (ฟรี ไม่ต้อง API key — แค่ whitelist URL ใน MT5)              |
//+------------------------------------------------------------------+
#property copyright "XAU Data Hub"
#property version   "1.00"
#property strict
#property script_show_inputs

#include <XAUDataHub/Config.mqh>
#include <XAUDataHub/Database.mqh>
#include <XAUDataHub/APIClients.mqh>

input bool InpRealtimeQuote     = true;   // ราคา XAUUSD ปัจจุบัน
input bool InpRelatedMarkets    = true;   // DXY, US10Y, Gold Fut, Silver, Oil
input bool InpHistoryAll        = true;   // OHLC ทุก interval
input bool InpHistory1m         = true;   // 1-min bars (7 วันล่าสุด)
input bool InpHistory5m         = true;
input bool InpHistory15m        = true;
input bool InpHistory60m        = true;
input bool InpHistoryDaily      = true;

void OnStart()
  {
   if(!DB_Open())
     {
      Print("❌ เปิด database ไม่ได้");
      return;
     }

   Print("========== Yahoo Finance: ดึงข้อมูล XAU/USD ==========");

   if(InpRealtimeQuote)
     {
      Print("\n[1] Spot quote XAU/USD ...");
      if(API_Yahoo_Quote()) Print("    ✓ บันทึกลง api_quotes");
      else                  Print("    ✗ FAIL — ดู error ด้านบน");
     }

   if(InpRelatedMarkets)
     {
      Print("\n[2] Related markets (DXY, US10Y, GC=F, SI=F, CL=F) ...");
      API_Yahoo_RelatedMarkets();
     }

   if(InpHistoryAll)
     {
      Print("\n[3] โหลด historical ทุก interval ...");
      API_Yahoo_LoadAllHistory();
     }
   else
     {
      if(InpHistory1m)    API_Yahoo_Historical("1m",  "7d");
      if(InpHistory5m)    API_Yahoo_Historical("5m",  "60d");
      if(InpHistory15m)   API_Yahoo_Historical("15m", "60d");
      if(InpHistory60m)   API_Yahoo_Historical("60m", "730d");
      if(InpHistoryDaily) API_Yahoo_Historical("1d",  "max");
     }

   Print("\n========== เสร็จสิ้น ==========");
   Print("ตรวจดูข้อมูลที่:");
   Print("  - ตาราง api_quotes  (ราคา snapshot)");
   Print("  - ตาราง ohlc        (OHLC ทุก timeframe, source='yahoo')");
   DB_Close();
  }
//+------------------------------------------------------------------+
