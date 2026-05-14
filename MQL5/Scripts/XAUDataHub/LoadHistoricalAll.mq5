//+------------------------------------------------------------------+
//|                                          LoadHistoricalAll.mq5  |
//|     Script เรียก 1 ครั้ง: โหลด historical จากทุก source           |
//+------------------------------------------------------------------+
#property copyright "XAU Data Hub"
#property version   "1.00"
#property strict
#property script_show_inputs

#include <XAUDataHub/Config.mqh>
#include <XAUDataHub/Database.mqh>
#include <XAUDataHub/BrokerCollector.mqh>
#include <XAUDataHub/APIClients.mqh>
#include <XAUDataHub/Indicators.mqh>

input bool InpBroker       = true;
input bool InpYahoo        = true;
input bool InpTwelveData   = false;
input bool InpFinnhub      = false;
input bool InpAlphaVantage = false;
input bool InpIndicators   = true;

void OnStart()
  {
   if(!DB_Open()) return;
   string symbol = Broker_ResolveSymbol();

   if(InpBroker)
     {
      Print("--- Broker history ---");
      Broker_CollectAllTimeframes(symbol, true);
     }
   if(InpYahoo)
     {
      Print("--- Yahoo Finance history ---");
      API_Yahoo_Historical("1m", "7d");
      API_Yahoo_Historical("5m", "60d");
      API_Yahoo_Historical("15m", "60d");
      API_Yahoo_Historical("60m", "2y");
      API_Yahoo_Historical("1d", "max");
     }
   if(InpTwelveData)
     {
      Print("--- TwelveData history ---");
      string intervals[] = {"1min", "5min", "15min", "1h", "4h", "1day"};
      for(int i=0; i<ArraySize(intervals); i++)
         API_TwelveData_TimeSeries(intervals[i], 1000);
     }
   if(InpFinnhub)
     {
      Print("--- Finnhub history ---");
      API_Finnhub_Candle("1", 7);
      API_Finnhub_Candle("5", 30);
      API_Finnhub_Candle("15", 60);
      API_Finnhub_Candle("60", 365);
      API_Finnhub_Candle("D", 1825);   // 5 ปี
     }
   if(InpAlphaVantage)
      API_AlphaVantage_FX_Daily();

   if(InpIndicators)
     {
      Print("--- Indicators ---");
      Indicators_CollectAll(symbol, 1000);
     }

   DB_Close();
   Print("===== Done =====");
  }
//+------------------------------------------------------------------+
