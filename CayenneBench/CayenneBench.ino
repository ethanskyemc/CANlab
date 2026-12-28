// CANlab CayenneBench 0.5.5 | ESP32 native TWAI, USB telemetry and idle timeout.
// Bench cluster only. Frame mappings based on InfoX1337's Porsche Cayenne petrol xConnect_link.
// SPDX-License-Identifier: GPL-3.0-or-later
#include <Arduino.h>
#include <driver/twai.h>
// LILYGO T-2CAN, CAN B. Leave the SPI CAN controller unused.
#define CL_TX 7
#define CL_RX 6
// 0.5.5: Report TWAI state, counters and TX success without bypassing ACK.
static bool txSeen=false;
static int rpm, kmh, gear, turns;
static esp_err_t initResult=ESP_FAIL;
static bool ready=false, active=false, identified=false;
static uint32_t lastData, lastTick;
static char line[80];
static unsigned used=0;
static bool overflow=false;

void sendFrame(unsigned id, byte a=0, byte b=0, byte c=0, byte d=0,
               byte e=0, byte f=0, byte g=0, byte h=0) {
  twai_message_t m={};
  m.identifier=id;
  m.ss=1;
  m.data_length_code=8;
  byte data[]={a,b,c,d,e,f,g,h};
  memcpy(m.data,data,8);
  if(twai_transmit(&m,0)!=ESP_OK) active=false;
}

void renderCluster(){
  int half=rpm/2, gate=half/400;
  int low=int(half/1.568627451)-gate*255;
  byte velocity=byte(kmh*0.611371);
  byte selector=gear==-2?34:gear==-1?35:gear==0?36:22+16*gear;
  sendFrame(0x3c0,0,0,3);
  sendFrame(0x30d);
  sendFrame(900);
  sendFrame(776);
  sendFrame(263,0,0,0,low<14?14:low,gate);
  sendFrame(259,0,0,0,0,velocity,velocity,0,velocity);
  sendFrame(915,0,0,0,selector);
  sendFrame(933);
  sendFrame(1634,0,0,1);
  sendFrame(1600,200,0,170,200);
  sendFrame(867,0,0,((turns&1)?150:0)+((turns&2)?105:0));
  sendFrame(0x677,0,0x20,78,0,0,0,80);
  sendFrame(0x5bf);
}

bool checkBus(bool report){
  twai_status_info_t st={};
  esp_err_t rc=twai_get_status_info(&st);
  if(rc!=ESP_OK){
    Serial.printf("ERR TWAI status %s\n",esp_err_to_name(rc));
    return false;
  }
  bool ok=st.state==TWAI_STATE_RUNNING && st.tx_error_counter<128;
  const char* name=st.state==TWAI_STATE_RUNNING?"RUN":st.state==TWAI_STATE_BUS_OFF?"BUS_OFF":
                   st.state==TWAI_STATE_RECOVERING?"RECOVERING":"STOPPED";
  if(report || !ok){
    Serial.printf("%s %s TEC=%u REC=%u fail=%u bus=%u TXok=%d\n",
      ok?"TWAI":"ERR TWAI",name,(unsigned)st.tx_error_counter,(unsigned)st.rx_error_counter,
      (unsigned)st.tx_failed_count,(unsigned)st.bus_error_count,int(txSeen));
  }
  return ok;
}

void command(){
  if(!strcmp(line,"STATUS?")){
    checkBus(true);
    return;
  }
  if(!strcmp(line,"CANLAB?")){
    active=false;
    identified=ready;
    if(ready)Serial.println("CAYENNE-TWAI/1");
    else Serial.printf("ERR TWAI init %s\n",esp_err_to_name(initResult));
    return;
  }
  if(!strcmp(line,"STOP")){
    active=identified=false;
    Serial.println("STOPPED");
    return;
  }
  int r,v,g,t; char extra;
  if(!identified || sscanf(line,"D %5d %4d %3d %2d%c",&r,&v,&g,&t,&extra)!=4 ||
     r<0 || r>8000 || v<0 || v>350 || g< -2 || g>8 || t<0 || t>3){
    active=false; Serial.println("ERR telemetry"); return;
  }
  if(!checkBus(false)){active=false;return;}
  rpm=r; kmh=v; gear=g; turns=t; lastData=millis(); active=true;
  Serial.println("OK");
}

void setup(){
  Serial.begin(115200);
  twai_general_config_t cfg=TWAI_GENERAL_CONFIG_DEFAULT((gpio_num_t)CL_TX,(gpio_num_t)CL_RX,TWAI_MODE_NORMAL);
  cfg.alerts_enabled=TWAI_ALERT_TX_SUCCESS;
  cfg.tx_queue_len=32; cfg.rx_queue_len=16; // A nonempty RX queue is mandatory even for output only.
  twai_timing_config_t timing=TWAI_TIMING_CONFIG_500KBITS();
  twai_filter_config_t filter=TWAI_FILTER_CONFIG_ACCEPT_ALL();
  initResult=twai_driver_install(&cfg,&timing,&filter);
  if(initResult==ESP_OK)initResult=twai_start();
  ready=initResult==ESP_OK;
}
void loop(){
  for(int i=0;i<128 && Serial.available();i++){
    char c=Serial.read();
    if(c=='\n'){
      line[used]=0;
      if(!overflow)command(); else active=false;
      used=0; overflow=false;
    }else if(c!='\r'){
      if(used<sizeof(line)-1)line[used++]=c; else overflow=true;
    }
  }
  if(ready){
    uint32_t alerts=0;
    if(twai_read_alerts(&alerts,0)==ESP_OK && (alerts&TWAI_ALERT_TX_SUCCESS))txSeen=true;
    twai_message_t ignored;
    for(int n=0;n<16 && twai_receive(&ignored,0)==ESP_OK;n++){}
  }
  uint32_t now=millis();
  if(active && now-lastData>=500)active=identified=false;
  if(active && now-lastTick>=20){lastTick=now;renderCluster();}
  delay(1);
}
