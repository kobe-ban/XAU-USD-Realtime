//+------------------------------------------------------------------+
//|                                             BrokerCollector.mqh |
//|     ดึงข้อมูล tick / OHLC จาก broker (built-in MT5)              |
//+------------------------------------------------------------------+
#property copyright "XAU Data Hub"
#property strict

#ifndef __XAUDATAHUB_BROKER_MQH__
#define __XAUDATAHUB_BROKER_MQH__

#include "Config.mqh"
#include "Database.mqh"

//+------------------------------------------------------------------+
//| ตรวจสอบและเลือก symbol สำหรับ XAU/USD                            |
//+------------------------------------------------------------------+
string Broker_ResolveSymbol()
  {
   string candidates[] = {BROKER_GOLD_SYMBOL, "XAUUSD", "GOLD", "XAUUSD.m", "XAUUSD.pro", "XAUUSDm", "XAU/USD"};
   for(int i=0; i<ArraySize(candidates); i++)
     {
      if(SymbolSelect(candidates[i], true))
        {
         if(SymbolInfoInteger(candidates[i], SYMBOL_VISIBLE) ||
            SymbolInfoDouble(candidates[i], SYMBOL_BID) > 0)
           {
            PrintFormat("[Broker] ใช้ symbol: %s", candidates[i]);
            return candidates[i];
           }
        }
     }
   PrintFormat("[Broker] ⚠ หาไม่เจอ ใช้ตามตั้งค่า: %s", BROKER_GOLD_SYMBOL);
   return BROKER_GOLD_SYMBOL;
  }

//+------------------------------------------------------------------+
//| เก็บ tick ปัจจุบัน                                                |
//+------------------------------------------------------------------+
bool Broker_CollectTick(const string symbol)
  {
   MqlTick tick;
   if(!SymbolInfoTick(symbol, tick))
     {
      PrintFormat("[Broker] อ่าน tick ไม่ได้: %s err=%d", symbol, GetLastError());
      return false;
     }
   double spread = (tick.ask - tick.bid);
   return DB_InsertTick(symbol, tick.time, tick.time_msc,
                        tick.bid, tick.ask, tick.last, (long)tick.volume,
                        spread, "broker");
  }

//+------------------------------------------------------------------+
//| เก็บ OHLC ของ timeframe ที่กำหนด (n bars ล่าสุด)                  |
//+------------------------------------------------------------------+
int Broker_CollectOHLC(const string symbol, ENUM_TIMEFRAMES tf, int bars)
  {
   MqlRates rates[];
   ArraySetAsSeries(rates, false);
   int got = CopyRates(symbol, tf, 0, bars, rates);
   if(got <= 0)
     {
      PrintFormat("[Broker] CopyRates fail %s %s err=%d", symbol, TF_ToString(tf), GetLastError());
      return 0;
     }
   string tf_str = TF_ToString(tf);
   int inserted = 0;
   for(int i=0; i<got; i++)
     {
      if(DB_InsertOHLC(symbol, tf_str, rates[i].time,
                       rates[i].open, rates[i].high, rates[i].low, rates[i].close,
                       (long)rates[i].tick_volume, (long)rates[i].real_volume,
                       (int)rates[i].spread, "broker"))
         inserted++;
     }
   PrintFormat("[Broker] %s %s: เก็บ %d/%d bars", symbol, tf_str, inserted, got);
   return inserted;
  }

//+------------------------------------------------------------------+
//| เก็บ OHLC ทุก timeframe                                          |
//+------------------------------------------------------------------+
void Broker_CollectAllTimeframes(const string symbol, bool full_history=false)
  {
   for(int i=0; i<ArraySize(TF_LIST); i++)
     {
      int bars = full_history ? TF_BARS[i] : 5;  // sync แค่ 5 แท่งล่าสุด หรือ full history
      Broker_CollectOHLC(symbol, TF_LIST[i], bars);
     }
  }

#endif // __XAUDATAHUB_BROKER_MQH__
//+------------------------------------------------------------------+
