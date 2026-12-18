#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <FastLED.h>
#include "layout.h"
#ifdef PL_WOKWI
static constexpr char SSID[] = "Wokwi-GUEST";
static constexpr char PASS[] = "";
static constexpr char URL[] = "http://host.wokwi.internal:8080/api/hardware/v1/r03/frame";
#else
static constexpr char SSID[] = "YOUR_WIFI";
static constexpr char PASS[] = "YOUR_PASSWORD";
static constexpr char URL[] = "http://192.168.1.100:8080/api/hardware/v1/r03/frame";
#endif
static constexpr int PIN_SER=23,PIN_CLK=18,PIN_LAT=19,PIN_OE=21;
static constexpr size_t ZC=sizeof(z)/sizeof(z[0]);
static constexpr bool ALLOW_SYNTHETIC=false;
CRGB A[N_A],B[N_B],C[N_C];CRGB *p[3]={A,B,C};
struct Frame {char epoch[33];uint32_t seq,received;uint8_t road[ZC],head[14];};
QueueHandle_t slot;
static void sendHeads(const uint8_t* h){
 uint64_t bits=(UINT64_C(1)<<48)-1;
 if(h)for(int j=0;j<14;j++)for(int k=0;k<3;k++)if(h[j]&(1U<<k))bits&=~(UINT64_C(1)<<(24*(j/7)+3*(j%7)+k));
 for(int i=47;i>=0;i--){digitalWrite(PIN_SER,!((bits>>i)&1U));delayMicroseconds(1);digitalWrite(PIN_CLK,LOW);delayMicroseconds(1);digitalWrite(PIN_CLK,HIGH);}
 digitalWrite(PIN_LAT,LOW);delayMicroseconds(1);digitalWrite(PIN_LAT,HIGH);
}
static void blank(){digitalWrite(PIN_OE,LOW);FastLED.clear(true);sendHeads(nullptr);}
static void show(const Frame& f){
 digitalWrite(PIN_OE,LOW);const CRGB colors[]={{0,0,0},{0,210,22},{230,105,0},{240,0,0}};
 for(size_t i=0;i<ZC;i++)fill_solid(p[z[i].branch]+z[i].start,z[i].len,colors[f.road[i]]);
 for(const Mask &m:masks)fill_solid(p[m.branch]+m.start,m.len,CRGB::Black);
 FastLED.show();sendHeads(f.head);digitalWrite(PIN_OE,HIGH);
}
static void pollNetwork(void *){
 for(;;){
  if(WiFi.status()==WL_CONNECTED){
   WiFiClient client;HTTPClient h;h.setConnectTimeout(250);h.setTimeout(250);h.useHTTP10(true);
   if(h.begin(client,URL)){
    if(h.GET()==200&&h.getSize()>=1&&h.getSize()<=4096){
     JsonDocument q;Frame f{};if(!deserializeJson(q,h.getStream(),DeserializationOption::NestingLimit(6))){
      const char *epoch=q["epoch"]|"";JsonObjectConst rr=q["roads"].as<JsonObjectConst>(),ss=q["heads"].as<JsonObjectConst>();
      bool ok=q["v"].as<int>()==1&&q["layout"]=="R03"&&q["map"]==PL_MAP&&strlen(epoch)==32&&q["seq"].is<uint32_t>()&&q["seq"].as<uint32_t>()>0&&q["age_ms"].is<uint32_t>()&&q["age_ms"].as<uint32_t>()<=1000&&rr.size()==ZC&&ss.size()==14&&q["synthetic"].is<bool>()&&(ALLOW_SYNTHETIC||!q["synthetic"].as<bool>());
      const char *map="OGYR";
      for(size_t j=0;j<ZC&&ok;j++){const char *k=rr[z[j].id]|"";const char *c=strlen(k)==1?strchr(map,k[0]):nullptr;ok=c!=nullptr;if(ok)f.road[j]=c-map;}
      for(int j=0;j<14&&ok;j++){char k[8];snprintf(k,sizeof k,"J%02d%c",j/2+1,j%2?'B':'A');int v=ss[k]|-1;ok=ss[k].is<int>()&&(v>=0&&v<=4);f.head[j]=v;if(j%2&&f.head[j-1]==4&&v==4)ok=false;}
      if(ok){strcpy(f.epoch,epoch);f.seq=q["seq"].as<uint32_t>();f.received=millis();xQueueOverwrite(slot,&f);}
     }
    }h.end();
   }
  }
  vTaskDelay(pdMS_TO_TICKS(200));
 }
}
void setup(){
 Serial.begin(115200);pinMode(PIN_OE,OUTPUT);digitalWrite(PIN_OE,LOW);
 pinMode(PIN_CLK,OUTPUT);digitalWrite(PIN_CLK,HIGH);pinMode(PIN_LAT,OUTPUT);digitalWrite(PIN_LAT,HIGH);pinMode(PIN_SER,OUTPUT);digitalWrite(PIN_SER,LOW);
 FastLED.addLeds<WS2812B,25,GRB>(A,N_A);FastLED.addLeds<WS2812B,26,GRB>(B,N_B);FastLED.addLeds<WS2812B,27,GRB>(C,N_C);FastLED.setBrightness(60);blank();
 slot=xQueueCreate(1,sizeof(Frame));if(!slot)return;WiFi.mode(WIFI_STA);WiFi.setAutoReconnect(true);WiFi.begin(SSID,PASS);xTaskCreatePinnedToCore(pollNetwork,"frame",8192,nullptr,1,nullptr,0);
}
void loop(){static uint32_t seq=0,last=0;static char run[33]={};static bool on=false;Frame f;
 if(slot&&xQueueReceive(slot,&f,0)==pdTRUE&&uint32_t(millis()-f.received)<500){
  if(strcmp(run,f.epoch)){blank();strcpy(run,f.epoch);seq=0;on=false;}
  if(f.seq>seq){
   seq=f.seq;last=f.received;show(f);
   if(!on) Serial.printf("R03 frame %lu applied\n", static_cast<unsigned long>(seq));
   on=true;
  }
 }
 if(on&&uint32_t(millis()-last)>1500){
  blank();on=false;
  Serial.println("R03 timeout: lights off");
 }
 delay(5);
}
