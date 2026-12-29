/*
  MeshTwin Cage: cage-state detection on the ESP32.

  The dashboard sends virtual sensor readings over USB. The chip computes the features,
  runs the decision tree and sends the state back. It also opens a "MeshTwin" Wi-Fi so
  phones can watch at http://192.168.4.1.

  Wi-Fi made our board reset on weak USB ports, so the radio runs at minimum power, the CPU
  at 80 MHz, and Wi-Fi stays off after a brownout. Set USE_WIFI to false to never start it.

  Serial, 115200 baud, one message per line:
    S,<seq>,<v_out m/s>,<v_in m/s>,<do_in mg/L>,<temp C>,<sal psu>,<ph>
    R0,<ratio>   clean-net calibration, V_in / V_out
    RESET        forget the fouling estimate
    TEST         check the built-in golden vectors
    HELLO        ask for the greeting
  Replies are JSON, for example {"seq":1,"state":"NORMAL","code":0,"conf":0.97,"us":216}

  Board: ESP32 Dev Module. The LED on GPIO 2 blinks slowly for a warning, fast for an alarm.
*/
#include "cage_logic.h"
#include "cage_model.h"
#include "golden_vectors.h"
#include "phone_page.h"
#include <WiFi.h>
#include <WebServer.h>
#include <DNSServer.h>
#include "esp_system.h"

const bool USE_WIFI = true;
const char* AP_NAME = "MeshTwin";
WebServer server(80);
DNSServer dns;
bool wifiOn = false;
const char* wifiNote = "arrêté";

// latest sample + answer, shown on the phone page
struct Latest {
  float v_out = 0, v_in = 0, d = 0, temp = 0, sal = 0, ph = 0, loss = 0, sat = 0, conf = 0;
  int code = 0;
  unsigned long us = 0, n = 0, at = 0;
} L;
uint8_t histBuf[40];
int histLen = 0;

const int LED_PIN = 2;
CageState st;
String line;
int lastCode = 0;
unsigned long lastBlink = 0;
bool ledOn = false;

void sendHello() {
  Serial.print("{\"hello\":\"MeshTwin-Cage-ESP32\",\"states\":");
  Serial.print(N_STATES);
  Serial.print(",\"r0\":");
  Serial.print(st.r0, 4);
  Serial.print(",\"wifi\":\"");
  Serial.print(wifiNote);
  Serial.println(wifiOn ? "\",\"ip\":\"192.168.4.1\"}" : "\"}");
}

void runSelfTest() {
  int ok = 0;
  for (int i = 0; i < N_GOLDEN; i++) {
    float c;
    if (predict_state(GOLDEN[i].x, &c) == GOLDEN[i].expected) ok++;
  }
  Serial.printf("{\"test\":\"golden\",\"pass\":%d,\"total\":%d}\n", ok, N_GOLDEN);
}

void handleSample(const String& s) {
  // S,seq,v_out,v_in,do,temp,sal,ph
  float v[7];
  int idx = 0;
  int start = 2;
  long seq = 0;
  for (int i = 2; i <= (int)s.length() && idx < 7; i++) {
    if (i == (int)s.length() || s[i] == ',') {
      String tok = s.substring(start, i);
      if (idx == 0)
        seq = tok.toInt();
      else
        v[idx - 1] = tok.toFloat();
      idx++;
      start = i + 1;
    }
  }
  if (idx < 7) {
    Serial.println("{\"error\":\"bad sample\"}");
    return;
  }
  unsigned long t0 = micros();
  float x[10], conf;
  make_features(st, v[0], v[1], v[2], v[3], v[4], v[5], x);
  int raw = predict_state(x, &conf);  // the tree's answer for this sample
  int code = stabilize(st, raw);      // after the stability rule
  unsigned long us = micros() - t0;
  lastCode = code;
  L.v_out = v[0];
  L.v_in = v[1];
  L.d = v[2];
  L.temp = v[3];
  L.sal = v[4];
  L.ph = v[5];
  L.loss = x[2];
  L.sat = x[4];
  L.conf = conf;
  L.code = code;
  L.us = us;
  L.n++;
  L.at = millis();
  if (histLen < 40)
    histBuf[histLen++] = code;
  else {
    memmove(histBuf, histBuf + 1, 39);
    histBuf[39] = code;
  }
  Serial.printf(
      "{\"seq\":%ld,\"state\":\"%s\",\"code\":%d,\"raw\":%d,\"conf\":%.3f,\"loss\":%.4f,\"sat\":%.1f,\"mm\":%"
      "d,\"us\":%lu,\"r0\":%.4f}\n",
      seq, STATE_NAMES[code], code, raw, conf, x[2], x[4], (int)x[8], us, st.r0);
}

void handleData() {
  String j;
  j.reserve(420);
  char b[300];
  snprintf(b, sizeof b,
           "{\"state\":\"%s\",\"conf\":%.3f,\"loss\":%.4f,\"sat\":%.1f,\"us\":%lu,\"n\":%lu,\"age_ms\":%lu,"
           "\"v_out\":%.3f,\"v_in\":%.3f,\"do\":%.2f,\"temp\":%.2f,\"sal\":%.2f,\"ph\":%.3f,\"src\":\"ESP32 "
           "Wi-Fi\",\"hist\":[",
           STATE_NAMES[L.code], L.conf, L.loss, L.sat, L.us, L.n, L.n ? millis() - L.at : 0UL, L.v_out,
           L.v_in, L.d, L.temp, L.sal, L.ph);
  j += b;
  for (int i = 0; i < histLen; i++) {
    if (i) j += ',';
    j += histBuf[i];
  }
  j += "]}";
  server.sendHeader("Cache-Control", "no-store");
  server.send(200, "application/json", j);
}

void startWifi() {
  if (!USE_WIFI) {
    wifiNote = "désactivé";
    return;
  }
  if (esp_reset_reason() == ESP_RST_BROWNOUT) {
    wifiNote = "non démarré après une baisse de tension - utiliser l'USB ou un chargeur";
    return;
  }
  WiFi.persistent(false);
  WiFi.mode(WIFI_AP);
  if (!WiFi.softAP(AP_NAME, nullptr, 6, 0, 8)) {
    wifiNote = "échec du démarrage";
    WiFi.mode(WIFI_OFF);
    return;
  }
  WiFi.setTxPower(WIFI_POWER_2dBm);     // lowest radio power, about 10 m range
  dns.start(53, "*", WiFi.softAPIP());  // any address -> this page (phones show a sign-in pop-up)
  server.on("/", []() { server.send_P(200, "text/html", PHONE_HTML); });
  server.on("/data", handleData);
  server.onNotFound([]() {
    server.sendHeader("Location", "http://192.168.4.1/");
    server.send(302, "text/plain", "");
  });
  server.begin();
  wifiOn = true;
  wifiNote = "actif";
}

void setup() {
  pinMode(LED_PIN, OUTPUT);
  setCpuFrequencyMhz(80);  // draws less current
  Serial.begin(115200);
  delay(300);
  sendHello();
  delay(700);  // let USB settle before the radio starts
  startWifi();
  sendHello();
}

void loop() {
  if (wifiOn) {
    dns.processNextRequest();
    server.handleClient();
  }
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      line.trim();
      if (line.startsWith("S,"))
        handleSample(line);
      else if (line.startsWith("R0,")) {
        float r = line.substring(3).toFloat();
        if (r > 0.05f && r <= 1.5f) st.r0 = r;
        sendHello();
      } else if (line == "RESET") {
        reset_memory(st);
        sendHello();
      } else if (line == "TEST")
        runSelfTest();
      else if (line == "HELLO")
        sendHello();
      line = "";
    } else if (line.length() < 120)
      line += c;
  }
  // LED: off = NORMAL, slow blink = warning, fast blink = critical/fault
  unsigned long period = 0;
  if (lastCode == 1 || lastCode == 3 || lastCode == 6)
    period = 600;  // FOULING_WARN, LOW_DO, THERMAL
  else if (lastCode != 0)
    period = 150;  // CRIT, HYPOXIA, CURRENT, FAULT
  if (period == 0) {
    digitalWrite(LED_PIN, LOW);
  } else if (millis() - lastBlink > period) {
    lastBlink = millis();
    ledOn = !ledOn;
    digitalWrite(LED_PIN, ledOn);
  }
}
