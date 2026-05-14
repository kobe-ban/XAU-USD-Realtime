//+------------------------------------------------------------------+
//|                                                ExportToCSV.mq5  |
//|     Export ตารางใน SQLite ออกเป็น CSV เพื่อ analyze ใน Python    |
//|                                                                  |
//|     CSV ถูกบันทึกที่ MQL5/Files/                                  |
//+------------------------------------------------------------------+
#property copyright "XAU Data Hub"
#property version   "1.00"
#property strict
#property script_show_inputs

#include <XAUDataHub/Config.mqh>
#include <XAUDataHub/Database.mqh>

input string InpTable = "ohlc";   // ticks, ohlc, api_quotes, indicators, news, run_log
input string InpOutputFile = "xauusd_export.csv";

void OnStart()
  {
   if(!DB_Open())
     {
      Print("❌ เปิด database ไม่ได้");
      return;
     }

   string sql = "SELECT * FROM " + InpTable + ";";
   int req = DatabasePrepare(g_db_handle, sql);
   if(req == INVALID_HANDLE)
     {
      PrintFormat("❌ Prepare fail err=%d", GetLastError());
      DB_Close();
      return;
     }

   int fh = FileOpen(InpOutputFile, FILE_WRITE|FILE_CSV|FILE_ANSI, ',');
   if(fh == INVALID_HANDLE)
     {
      PrintFormat("❌ เปิดไฟล์ไม่ได้: %s err=%d", InpOutputFile, GetLastError());
      DatabaseFinalize(req);
      DB_Close();
      return;
     }

   //--- header
   int cols = DatabaseColumnsCount(req);
   string header_line = "";
   for(int c=0; c<cols; c++)
     {
      string col_name;
      DatabaseColumnName(req, c, col_name);
      if(c > 0) header_line += ",";
      header_line += col_name;
     }
   FileWrite(fh, header_line);

   //--- rows
   long row_count = 0;
   while(DatabaseRead(req))
     {
      string row = "";
      for(int c=0; c<cols; c++)
        {
         if(c > 0) row += ",";
         string v;
         DatabaseColumnText(req, c, v);
         //--- escape CSV
         if(StringFind(v, ",") >= 0 || StringFind(v, "\"") >= 0)
           {
            StringReplace(v, "\"", "\"\"");
            v = "\"" + v + "\"";
           }
         row += v;
        }
      FileWrite(fh, row);
      row_count++;
     }

   FileClose(fh);
   DatabaseFinalize(req);
   PrintFormat("✓ Export %s -> %s (%I64d rows)", InpTable, InpOutputFile, row_count);
   DB_Close();
  }
//+------------------------------------------------------------------+
