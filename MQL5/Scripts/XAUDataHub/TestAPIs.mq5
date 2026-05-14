//+------------------------------------------------------------------+
//|                                                    TestAPIs.mq5 |
//|     ทดสอบทุก API ทีละตัวเพื่อตรวจสอบว่า WebRequest ทำงาน         |
//+------------------------------------------------------------------+
#property copyright "XAU Data Hub"
#property version   "1.00"
#property strict

#include <XAUDataHub/Config.mqh>
#include <XAUDataHub/Database.mqh>
#include <XAUDataHub/APIClients.mqh>

void OnStart()
  {
   if(!DB_Open()) return;

   Print("\n========== ทดสอบ API ทั้งหมด ==========");

   Print("\n[1/6] Yahoo Finance...");
   if(API_Yahoo_Quote()) Print("  ✓ OK"); else Print("  ✗ FAIL");

   Print("\n[2/6] TwelveData...");
   if(API_TwelveData_Quote()) Print("  ✓ OK"); else Print("  ✗ FAIL");

   Print("\n[3/6] MetalPriceAPI...");
   if(API_MetalPrice_Quote()) Print("  ✓ OK"); else Print("  ✗ FAIL");

   Print("\n[4/6] Gold-API...");
   if(API_GoldAPI_Quote()) Print("  ✓ OK"); else Print("  ✗ FAIL");

   Print("\n[5/6] Alpha Vantage...");
   if(API_AlphaVantage_Quote()) Print("  ✓ OK"); else Print("  ✗ FAIL");

   Print("\n[6/6] Finnhub...");
   if(API_Finnhub_Quote()) Print("  ✓ OK"); else Print("  ✗ FAIL");

   Print("\n========== เสร็จสิ้น ==========");
   Print("ดูข้อมูลที่บันทึกได้จากตาราง api_quotes");
   DB_Close();
  }
//+------------------------------------------------------------------+
