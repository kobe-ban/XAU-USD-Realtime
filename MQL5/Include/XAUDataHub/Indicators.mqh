//+------------------------------------------------------------------+
//|                                                 Indicators.mqh |
//|       คำนวณ technical indicators จาก built-in MT5 functions      |
//+------------------------------------------------------------------+
#property copyright "XAU Data Hub"
#property strict

#ifndef __XAUDATAHUB_INDICATORS_MQH__
#define __XAUDATAHUB_INDICATORS_MQH__

#include "Config.mqh"
#include "Database.mqh"

//+------------------------------------------------------------------+
//| คำนวณ indicators ทั้งหมดของ symbol+tf แล้วบันทึก                  |
//+------------------------------------------------------------------+
bool Indicators_CollectFor(const string symbol, ENUM_TIMEFRAMES tf, int n_bars=200)
  {
   string tf_str = TF_ToString(tf);

   //--- handles
   int h_rsi   = iRSI(symbol, tf, 14, PRICE_CLOSE);
   int h_ma20  = iMA(symbol, tf, 20, 0, MODE_SMA, PRICE_CLOSE);
   int h_ma50  = iMA(symbol, tf, 50, 0, MODE_SMA, PRICE_CLOSE);
   int h_ma200 = iMA(symbol, tf, 200, 0, MODE_SMA, PRICE_CLOSE);
   int h_ema20 = iMA(symbol, tf, 20, 0, MODE_EMA, PRICE_CLOSE);
   int h_ema50 = iMA(symbol, tf, 50, 0, MODE_EMA, PRICE_CLOSE);
   int h_macd  = iMACD(symbol, tf, 12, 26, 9, PRICE_CLOSE);
   int h_bb    = iBands(symbol, tf, 20, 0, 2.0, PRICE_CLOSE);
   int h_atr   = iATR(symbol, tf, 14);
   int h_stoch = iStochastic(symbol, tf, 14, 3, 3, MODE_SMA, STO_LOWHIGH);

   if(h_rsi == INVALID_HANDLE || h_macd == INVALID_HANDLE || h_bb == INVALID_HANDLE)
     {
      PrintFormat("[Indicators] handle invalid %s %s", symbol, tf_str);
      return false;
     }

   //--- รอข้อมูลพร้อม
   int wait = 0;
   while(BarsCalculated(h_rsi) < n_bars && wait < 30) { Sleep(100); wait++; }

   //--- buffers
   double rsi[], ma20[], ma50[], ma200[], ema20[], ema50[];
   double macd_main[], macd_sig[];
   double bb_u[], bb_m[], bb_l[];
   double atr[], stk[], std[];

   ArraySetAsSeries(rsi, true);
   ArraySetAsSeries(ma20, true); ArraySetAsSeries(ma50, true); ArraySetAsSeries(ma200, true);
   ArraySetAsSeries(ema20, true); ArraySetAsSeries(ema50, true);
   ArraySetAsSeries(macd_main, true); ArraySetAsSeries(macd_sig, true);
   ArraySetAsSeries(bb_u, true); ArraySetAsSeries(bb_m, true); ArraySetAsSeries(bb_l, true);
   ArraySetAsSeries(atr, true); ArraySetAsSeries(stk, true); ArraySetAsSeries(std, true);

   if(CopyBuffer(h_rsi, 0, 0, n_bars, rsi) <= 0) return false;
   CopyBuffer(h_ma20, 0, 0, n_bars, ma20);
   CopyBuffer(h_ma50, 0, 0, n_bars, ma50);
   CopyBuffer(h_ma200, 0, 0, n_bars, ma200);
   CopyBuffer(h_ema20, 0, 0, n_bars, ema20);
   CopyBuffer(h_ema50, 0, 0, n_bars, ema50);
   CopyBuffer(h_macd, 0, 0, n_bars, macd_main);
   CopyBuffer(h_macd, 1, 0, n_bars, macd_sig);
   CopyBuffer(h_bb, 1, 0, n_bars, bb_u);  // upper
   CopyBuffer(h_bb, 0, 0, n_bars, bb_m);  // middle
   CopyBuffer(h_bb, 2, 0, n_bars, bb_l);  // lower
   CopyBuffer(h_atr, 0, 0, n_bars, atr);
   CopyBuffer(h_stoch, 0, 0, n_bars, stk);
   CopyBuffer(h_stoch, 1, 0, n_bars, std);

   //--- time array
   datetime times[];
   ArraySetAsSeries(times, true);
   if(CopyTime(symbol, tf, 0, n_bars, times) <= 0) return false;

   int inserted = 0;
   for(int i=0; i<n_bars && i<ArraySize(times); i++)
     {
      double r   = (i<ArraySize(rsi))   ? rsi[i]   : 0;
      double m20 = (i<ArraySize(ma20))  ? ma20[i]  : 0;
      double m50 = (i<ArraySize(ma50))  ? ma50[i]  : 0;
      double m200= (i<ArraySize(ma200)) ? ma200[i] : 0;
      double e20 = (i<ArraySize(ema20)) ? ema20[i] : 0;
      double e50 = (i<ArraySize(ema50)) ? ema50[i] : 0;
      double mm  = (i<ArraySize(macd_main)) ? macd_main[i] : 0;
      double ms  = (i<ArraySize(macd_sig))  ? macd_sig[i]  : 0;
      double mh  = mm - ms;
      double bu  = (i<ArraySize(bb_u)) ? bb_u[i] : 0;
      double bm  = (i<ArraySize(bb_m)) ? bb_m[i] : 0;
      double bl  = (i<ArraySize(bb_l)) ? bb_l[i] : 0;
      double a   = (i<ArraySize(atr)) ? atr[i] : 0;
      double k   = (i<ArraySize(stk)) ? stk[i] : 0;
      double d   = (i<ArraySize(std)) ? std[i] : 0;

      if(DB_InsertIndicator(symbol, tf_str, times[i], r, m20, m50, m200,
                            e20, e50, mm, ms, mh, bu, bm, bl, a, k, d))
         inserted++;
     }

   //--- cleanup handles
   IndicatorRelease(h_rsi);   IndicatorRelease(h_ma20);  IndicatorRelease(h_ma50);
   IndicatorRelease(h_ma200); IndicatorRelease(h_ema20); IndicatorRelease(h_ema50);
   IndicatorRelease(h_macd);  IndicatorRelease(h_bb);    IndicatorRelease(h_atr);
   IndicatorRelease(h_stoch);

   PrintFormat("[Indicators] %s %s: เก็บ %d/%d", symbol, tf_str, inserted, n_bars);
   return true;
  }

//+------------------------------------------------------------------+
//| คำนวณทุก timeframe                                                |
//+------------------------------------------------------------------+
void Indicators_CollectAll(const string symbol, int n_bars=200)
  {
   for(int i=0; i<ArraySize(TF_LIST); i++)
      Indicators_CollectFor(symbol, TF_LIST[i], n_bars);
  }

#endif // __XAUDATAHUB_INDICATORS_MQH__
//+------------------------------------------------------------------+
