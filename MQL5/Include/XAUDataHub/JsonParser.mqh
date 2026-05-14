//+------------------------------------------------------------------+
//|                                                  JsonParser.mqh |
//|       Lightweight JSON value extractor for XAU Data Hub          |
//|   (เพียงพอสำหรับการดึง field ที่ต้องการ ไม่ใช่ JSON parser เต็มรูปแบบ)|
//+------------------------------------------------------------------+
#property copyright "XAU Data Hub"
#property strict

#ifndef __XAUDATAHUB_JSON_MQH__
#define __XAUDATAHUB_JSON_MQH__

//+------------------------------------------------------------------+
//| คืนค่า substring ของค่า field แบบ "key": <value>                 |
//| รองรับ number, string, bool, null                                |
//+------------------------------------------------------------------+
string JsonGetRaw(const string &json, const string key)
  {
   string needle = "\"" + key + "\"";
   int pos = StringFind(json, needle);
   if(pos < 0) return "";
   pos = StringFind(json, ":", pos);
   if(pos < 0) return "";
   pos++;
   // ข้าม whitespace
   while(pos < StringLen(json))
     {
      ushort ch = StringGetCharacter(json, pos);
      if(ch != ' ' && ch != '\t' && ch != '\n' && ch != '\r') break;
      pos++;
     }
   if(pos >= StringLen(json)) return "";

   ushort first = StringGetCharacter(json, pos);
   // string
   if(first == '"')
     {
      pos++;
      string out = "";
      while(pos < StringLen(json))
        {
         ushort c = StringGetCharacter(json, pos);
         if(c == '\\' && pos+1 < StringLen(json))
           {
            ushort nx = StringGetCharacter(json, pos+1);
            if(nx == 'n') out += "\n";
            else if(nx == 't') out += "\t";
            else if(nx == 'r') out += "\r";
            else out += ShortToString(nx);
            pos += 2;
            continue;
           }
         if(c == '"') break;
         out += ShortToString(c);
         pos++;
        }
      return out;
     }
   // object / array / primitive
   int depth = 0;
   string out = "";
   while(pos < StringLen(json))
     {
      ushort c = StringGetCharacter(json, pos);
      if(c == '{' || c == '[') depth++;
      else if(c == '}' || c == ']')
        {
         if(depth == 0) break;
         depth--;
        }
      else if(c == ',' && depth == 0) break;
      out += ShortToString(c);
      pos++;
     }
   // trim
   StringTrimLeft(out);
   StringTrimRight(out);
   return out;
  }

double JsonGetDouble(const string &json, const string key, double def=0.0)
  {
   string s = JsonGetRaw(json, key);
   if(s == "" || s == "null") return def;
   return (double)StringToDouble(s);
  }

long JsonGetLong(const string &json, const string key, long def=0)
  {
   string s = JsonGetRaw(json, key);
   if(s == "" || s == "null") return def;
   return (long)StringToInteger(s);
  }

string JsonGetString(const string &json, const string key, string def="")
  {
   string s = JsonGetRaw(json, key);
   if(s == "" || s == "null") return def;
   return s;
  }

//+------------------------------------------------------------------+
//| ดึงค่าใน array ที่ key ระบุไว้ (สำหรับ Yahoo/TwelveData)         |
//| คืนค่าเป็น array string ของ element ใน array                     |
//+------------------------------------------------------------------+
int JsonGetArray(const string &json, const string key, string &out[])
  {
   ArrayResize(out, 0);
   string raw = JsonGetRaw(json, key);
   if(StringLen(raw) < 2) return 0;
   if(StringGetCharacter(raw,0) != '[') return 0;
   int pos = 1;
   int depth = 0;
   string buf = "";
   bool in_str = false;
   while(pos < StringLen(raw)-1)
     {
      ushort c = StringGetCharacter(raw, pos);
      if(c == '"' && (pos==0 || StringGetCharacter(raw,pos-1) != '\\')) in_str = !in_str;
      if(!in_str)
        {
         if(c == '{' || c == '[') depth++;
         else if(c == '}' || c == ']') depth--;
         else if(c == ',' && depth == 0)
           {
            StringTrimLeft(buf);
            StringTrimRight(buf);
            int n = ArraySize(out);
            ArrayResize(out, n+1);
            out[n] = buf;
            buf = "";
            pos++;
            continue;
           }
        }
      buf += ShortToString(c);
      pos++;
     }
   StringTrimLeft(buf);
   StringTrimRight(buf);
   if(StringLen(buf) > 0)
     {
      int n = ArraySize(out);
      ArrayResize(out, n+1);
      out[n] = buf;
     }
   return ArraySize(out);
  }

#endif // __XAUDATAHUB_JSON_MQH__
//+------------------------------------------------------------------+
