//+------------------------------------------------------------------+
//|                                                       News.mqh |
//|       ดึงข่าว / economic calendar เกี่ยวกับ XAU/USD              |
//+------------------------------------------------------------------+
#property copyright "XAU Data Hub"
#property strict

#ifndef __XAUDATAHUB_NEWS_MQH__
#define __XAUDATAHUB_NEWS_MQH__

#include "Config.mqh"
#include "Database.mqh"
#include "JsonParser.mqh"
#include "APIClients.mqh"   // ใช้ HTTP_GET

//+------------------------------------------------------------------+
//| 1) MT5 Economic Calendar (built-in - ฟรี)                        |
//|    ดึง event ที่เกี่ยวกับ USD เพราะส่งผลต่อ XAU/USD               |
//+------------------------------------------------------------------+
int News_CollectMT5Calendar(int hours_ahead=24, int hours_back=24)
  {
   datetime from = TimeCurrent() - hours_back * 3600;
   datetime to   = TimeCurrent() + hours_ahead * 3600;

   MqlCalendarValue values[];
   int n = CalendarValueHistory(values, from, to, "US");
   if(n <= 0)
     {
      PrintFormat("[News] MT5 Calendar: ไม่มี event (err=%d)", GetLastError());
      return 0;
     }

   int inserted = 0;
   for(int i=0; i<n; i++)
     {
      MqlCalendarEvent event;
      if(!CalendarEventById(values[i].event_id, event)) continue;

      string raw = StringFormat(
         "{\"actual\":%.4f,\"forecast\":%.4f,\"previous\":%.4f,\"importance\":%d}",
         values[i].actual_value / 1000000.0,
         values[i].forecast_value / 1000000.0,
         values[i].prev_value / 1000000.0,
         (int)event.importance);

      string category = EnumToString(event.type);
      string related  = "USD";

      if(DB_InsertNews("mt5_calendar", values[i].time, event.name,
                       category, related, "", raw))
         inserted++;
     }
   PrintFormat("[News] MT5 Calendar: เก็บ %d events", inserted);
   return inserted;
  }

//+------------------------------------------------------------------+
//| 2) Finnhub Forex News (need API key)                             |
//+------------------------------------------------------------------+
int News_CollectFinnhubForex(int days_back=3)
  {
   string url = StringFormat(
      "https://finnhub.io/api/v1/news?category=forex&token=%s", API_KEY_FINNHUB);
   string body;
   if(!HTTP_GET(url, body)) return 0;

   // ตอบกลับเป็น array — ใช้ตัด element ด้วย parser ของเรา
   // เนื่องจาก JSON root เป็น array ไม่ใช่ object
   // เราจะ wrap แล้ว parse
   string wrapped = "{\"data\":" + body + "}";
   string items[];
   int n = JsonGetArray(wrapped, "data", items);
   if(n == 0) { Print("[News] Finnhub: empty"); return 0; }

   int inserted = 0;
   for(int i=0; i<n && i<50; i++)  // limit 50 ล่าสุด
     {
      string headline = JsonGetString(items[i], "headline");
      string url2     = JsonGetString(items[i], "url");
      string category = JsonGetString(items[i], "category");
      string related  = JsonGetString(items[i], "related");
      long   t        = JsonGetLong(items[i], "datetime");

      // กรองเฉพาะที่เกี่ยวกับ gold / XAU / USD
      string lower = headline;
      StringToLower(lower);
      if(StringFind(lower, "gold") < 0 &&
         StringFind(lower, "xau")  < 0 &&
         StringFind(lower, "dollar") < 0 &&
         StringFind(lower, "fed")   < 0 &&
         StringFind(related, "XAU") < 0)
         continue;

      if(DB_InsertNews("finnhub_forex", (datetime)t, headline, category,
                       related, url2, items[i]))
         inserted++;
     }
   PrintFormat("[News] Finnhub: เก็บ %d ข่าวที่เกี่ยวข้อง", inserted);
   return inserted;
  }

//+------------------------------------------------------------------+
//| 3) เก็บข่าวทั้งหมด                                                |
//+------------------------------------------------------------------+
void News_CollectAll()
  {
   PrintFormat("=== [%s] ดึงข่าว ===", TimeToString(TimeCurrent()));
   News_CollectMT5Calendar(24, 24);
   News_CollectFinnhubForex();
  }

#endif // __XAUDATAHUB_NEWS_MQH__
//+------------------------------------------------------------------+
