// SHADOWHUNTER sensor node  (YD-ESP32-S3 + DHT22 + DHT11)
//
// Reads the DHT22 and publishes over MQTT with mutual TLS.
// The private key is generated on this board and is never printed or sent anywhere.
// Only a certificate request leaves the board. The gateway CA signs it.
//
// Wiring:  white DHT22   + -> 3V3        out -> GPIO 4   - -> GND
//          blue DHT11    middle -> 3V3   S -> GPIO 5     - -> GND
//
// The DHT22 is the main sensor. The DHT11 checks it: both sit side by side, so a large
// difference means one was heated, tampered with or is faulty. The build works without it.
//
// LED:     blue = connecting   green = secure and sending
//          amber = sensor not answering   red = attack mode
//
// BOOT button (after start-up), for the demo:
//   1 press    three impossible readings (99.9 C)
//   2 presses  writes to another device's topic
//   3 presses  message flood for 30 seconds
//   hold 1 s   stop and go back to normal
//
// Setup over USB serial at 115200 baud (use laptop/provision.py):
//   status | csr | newkey | put ca | put cert | wifi<TAB>ssid<TAB>password | gw<TAB>ip
//   attack fake | attack topic | attack flood | stop | reboot

#include <WiFi.h>
#include <Preferences.h>
#include <DHT.h>
#include "mqtt_client.h"
#include "esp_wifi.h"
#include "esp_random.h"
#include "mbedtls/pk.h"
#include "mbedtls/ecp.h"
#include "mbedtls/x509_csr.h"

volatile bool wifiRefused = false;                  // set when the access point ends an attempt

SET_LOOP_TASK_STACK_SIZE(16 * 1024);

static const char *DEVICE_ID    = "sensor01";
static const char *OTHER_DEVICE = "sensor02b";
static const char *GATEWAY_NAME = "gw.grp9.lab";   // must match the gateway certificate
static const int   GATEWAY_PORT = 18883;           // relay on the laptop, which passes on to 8883

#define DHT_PIN   4
#define DHT2_PIN  5
#define RGB_PIN   48
#undef BOOT_PIN
#define BOOT_PIN  0

const uint32_t SEND_EVERY_MS  = 5000;
const uint32_t FLOOD_FOR_MS   = 30000;
const uint32_t FLOOD_EVERY_MS = 50;

DHT dht(DHT_PIN, DHT22);
DHT dht2(DHT2_PIN, DHT11);
Preferences prefs;
String caPem, certPem, keyPem, wifiSsid, wifiPass, gwIp;   // kept in memory while MQTT runs

esp_mqtt_client_handle_t mqtt = nullptr;
volatile bool mqttUp = false;
bool mqttStarted = false;

float tempC = NAN, humidity = NAN;
float temp2 = NAN, humidity2 = NAN;
bool sensorOk = false, sensor2Ok = false;
uint32_t seq = 0, lastSend = 0, lastFlood = 0, floodUntil = 0, redUntil = 0;

String line, pemTarget, pemBuffer;

// ---------------------------------------------------------------- random numbers for mbedTLS

static int hwRandom(void *, unsigned char *out, size_t len) {
  esp_fill_random(out, len);   // true random while the WiFi radio is on
  return 0;
}

// ---------------------------------------------------------------- key and certificate request

bool makeKey() {
  mbedtls_pk_context pk;
  mbedtls_pk_init(&pk);
  unsigned char pem[512] = {0};
  bool ok = mbedtls_pk_setup(&pk, mbedtls_pk_info_from_type(MBEDTLS_PK_ECKEY)) == 0 &&
            mbedtls_ecp_gen_key(MBEDTLS_ECP_DP_SECP256R1, mbedtls_pk_ec(pk), hwRandom, nullptr) == 0 &&
            mbedtls_pk_write_key_pem(&pk, pem, sizeof(pem)) == 0;
  if (ok) {
    keyPem = (const char *)pem;
    ok = prefs.putString("key", keyPem) == keyPem.length();
    prefs.remove("cert");      // an old certificate does not match a new key
    certPem = "";
  }
  memset(pem, 0, sizeof(pem));
  mbedtls_pk_free(&pk);
  return ok;
}

void printCsr() {
  if (keyPem.isEmpty() && !makeKey()) { Serial.println("ERR could not create a key"); return; }
  mbedtls_pk_context pk;
  mbedtls_x509write_csr req;
  mbedtls_pk_init(&pk);
  mbedtls_x509write_csr_init(&req);
  static unsigned char pem[1024];
  String subject = String("CN=") + DEVICE_ID;
  int rc = mbedtls_pk_parse_key(&pk, (const unsigned char *)keyPem.c_str(), keyPem.length() + 1,
                                nullptr, 0, hwRandom, nullptr);
  if (rc == 0) rc = mbedtls_x509write_csr_set_subject_name(&req, subject.c_str());
  if (rc == 0) {
    mbedtls_x509write_csr_set_md_alg(&req, MBEDTLS_MD_SHA256);
    mbedtls_x509write_csr_set_key(&req, &pk);
    rc = mbedtls_x509write_csr_pem(&req, pem, sizeof(pem), hwRandom, nullptr);
  }
  if (rc == 0) { Serial.println("CSR"); Serial.print((const char *)pem); Serial.println("END"); }
  else Serial.printf("ERR certificate request failed (-0x%04x)\n", (unsigned)-rc);
  mbedtls_x509write_csr_free(&req);
  mbedtls_pk_free(&pk);
}

// ---------------------------------------------------------------- WiFi

// Phone hotspots block a device that retries many times a second, so try once every 10 s.
// Attempts step through radio powers, with and without 802.11n, first as WPA2 and then as WPA3/WPA2.
void keepWifi() {
  static uint32_t last = 0;
  static uint8_t tries = 0;
  if (WiFi.status() == WL_CONNECTED || wifiSsid.isEmpty()) return;
  // A slow password handshake gets 25 s. Cutting it at 10 s looked like a failure when it was not.
  if (last && millis() - last < (wifiRefused ? 5000 : 25000)) return;
  last = millis();
  static const struct { wifi_power_t power; const char *label; bool basic; } MODES[] = {
    {WIFI_POWER_11dBm, "11 dBm", true}, {WIFI_POWER_11dBm, "11 dBm", false}, {WIFI_POWER_15dBm, "15 dBm", true},
    {WIFI_POWER_8_5dBm, "8.5 dBm", true}, {WIFI_POWER_19_5dBm, "19.5 dBm", true}, {WIFI_POWER_19_5dBm, "19.5 dBm", false}};
  auto &m = MODES[tries % 6];
  bool wpa2Only = (tries / 6 + 1) & 1;
  tries++;
  esp_wifi_disconnect();
  delay(100);
  wifiRefused = false;
  esp_wifi_set_protocol(WIFI_IF_STA, WIFI_PROTOCOL_11B | WIFI_PROTOCOL_11G | (m.basic ? 0 : WIFI_PROTOCOL_11N));
  esp_wifi_set_bandwidth(WIFI_IF_STA, WIFI_BW_HT20);
  esp_wifi_set_ps(WIFI_PS_NONE);
  WiFi.setTxPower(m.power);
  WiFi.begin(wifiSsid.c_str(), wifiPass.c_str(), 0, nullptr, false);
  if (wpa2Only) esp_wifi_disable_pmf_config(WIFI_IF_STA);
  Serial.printf("WiFi try %u: %s, %s, %s\n", tries, wpa2Only ? "WPA2 only" : "WPA3 or WPA2", m.label,
                m.basic ? "802.11b/g" : "802.11n");
  esp_wifi_connect();
}

// ---------------------------------------------------------------- MQTT over mutual TLS

void onMqtt(void *, esp_event_base_t, int32_t id, void *data) {
  auto *e = (esp_mqtt_event_handle_t)data;
  if (id == MQTT_EVENT_CONNECTED) {
    mqttUp = true;
    Serial.println("MQTT connected over mutual TLS");
  } else if (id == MQTT_EVENT_DISCONNECTED) {
    mqttUp = false;
    Serial.println("MQTT disconnected");
  } else if (id == MQTT_EVENT_ERROR && e->error_handle) {
    Serial.printf("MQTT error: tls=0x%x cert_flags=0x%x socket=%d refused=%d\n",
                  e->error_handle->esp_tls_last_esp_err, e->error_handle->esp_tls_cert_verify_flags,
                  e->error_handle->esp_transport_sock_errno, e->error_handle->connect_return_code);
  }
}

void startMqtt() {
  if (mqttStarted || caPem.isEmpty() || certPem.isEmpty() || keyPem.isEmpty()) return;
  static String host;
  host = gwIp.isEmpty() ? WiFi.gatewayIP().toString() : gwIp;   // the laptop hotspot by default
  esp_mqtt_client_config_t c = {};
  c.broker.address.hostname  = host.c_str();
  c.broker.address.port      = GATEWAY_PORT;
  c.broker.address.transport = MQTT_TRANSPORT_OVER_SSL;
  c.broker.verification.certificate = caPem.c_str();
  c.broker.verification.common_name = GATEWAY_NAME;             // we dial an IP but check the name
  c.credentials.client_id = "sensor01-esp32";
  c.credentials.authentication.certificate = certPem.c_str();
  c.credentials.authentication.key         = keyPem.c_str();
  c.session.keepalive = 15;
  c.network.reconnect_timeout_ms = 3000;
  c.outbox.limit = 16 * 1024;
  mqtt = esp_mqtt_client_init(&c);
  if (!mqtt) { Serial.println("ERR MQTT setup failed"); return; }
  esp_mqtt_client_register_event(mqtt, MQTT_EVENT_ANY, onMqtt, nullptr);
  mqttStarted = esp_mqtt_client_start(mqtt) == ESP_OK;
  Serial.printf("Connecting to %s:%d as %s, expecting %s\n", host.c_str(), GATEWAY_PORT, DEVICE_ID, GATEWAY_NAME);
}

#include "update.h"

bool publishReading(const char *device, float t, float h, int qos, bool withSecond = false) {
  if (!mqttUp) return false;
  char topic[64], body[420], stamp[32] = "", second[48] = "", note[84] = "";
  if (withSecond && sensor2Ok) snprintf(second, sizeof(second), ",\"temp2\":%.1f,\"humidity2\":%.1f", temp2, humidity2);
  if (withSecond) {                                // normal readings carry the last update result once
    char copy[64];
    portENTER_CRITICAL(&noteLock);
    strlcpy(copy, updateNote, sizeof(copy));
    updateNote[0] = 0;
    portEXIT_CRITICAL(&noteLock);
    if (copy[0]) snprintf(note, sizeof(note), ",\"update\":\"%s\"", copy);
  }
  time_t now = time(nullptr);
  if (now > 1700000000) snprintf(stamp, sizeof(stamp), ",\"ts\":%lld", (long long)now);
  snprintf(topic, sizeof(topic), "campus/%s/telemetry", device);
  snprintf(body, sizeof(body), "{\"device\":\"%s\",\"temp\":%.1f,\"humidity\":%.1f,\"seq\":%lu,\"rssi\":%d,\"source\":\"esp32\",\"fw\":%d%s%s%s}",
           DEVICE_ID, t, h, (unsigned long)++seq, WiFi.RSSI(), FW_VERSION, second, stamp, note);
  return esp_mqtt_client_publish(mqtt, topic, body, 0, qos, 0) >= 0;
}

// ---------------------------------------------------------------- demo attacks

void attack(int kind) {
  if (!mqttUp) { Serial.println("ERR not connected, attack not started"); return; }
  if (kind == 1) {
    for (int i = 0; i < 3; i++) publishReading(DEVICE_ID, 99.9, isnan(humidity) ? 0 : humidity, 1);
    Serial.println("ATTACK impossible readings sent");
    redUntil = millis() + 3000;
  } else if (kind == 2) {
    for (int i = 0; i < 5; i++) publishReading(OTHER_DEVICE, 25.0, 50.0, 1);
    Serial.println("ATTACK wrote to another device's topic");
    redUntil = millis() + 3000;
  } else {
    if (!sensorOk) { Serial.println("ERR sensor not answering, flood not started"); return; }
    floodUntil = redUntil = millis() + FLOOD_FOR_MS;
    Serial.println("ATTACK flood started");
  }
}

void stopAttack() { floodUntil = redUntil = 0; Serial.println("NORMAL"); }

void watchButton() {
  static bool down = false, held = false;
  static uint32_t changed = 0;
  static int presses = 0;
  uint32_t now = millis();
  bool d = digitalRead(BOOT_PIN) == LOW;
  if (d != down && now - changed > 40) {
    down = d; changed = now;
    if (down) held = false;
    else if (!held) presses++;
  }
  if (down && !held && now - changed > 1000) { held = true; presses = 0; stopAttack(); }
  if (!down && presses && now - changed > 500) { attack(min(presses, 3)); presses = 0; }
}

// ---------------------------------------------------------------- serial setup

void printStatus() {
  Serial.printf("STATUS {\"fw\":%d,\"key\":%s,\"cert\":%s,\"ca\":%s,\"ssid_set\":%s,\"wifi\":%s,"
                "\"ip\":\"%s\",\"rssi\":%d,\"mqtt\":%s,\"sensor\":%s,\"sensor2\":%s,\"temp\":%.1f,\"humidity\":%.1f,\"temp2\":%.1f,\"humidity2\":%.1f,\"seq\":%lu}\n",
                FW_VERSION, keyPem.isEmpty() ? "false" : "true", certPem.isEmpty() ? "false" : "true",
                caPem.isEmpty() ? "false" : "true", wifiSsid.isEmpty() ? "false" : "true",
                WiFi.status() == WL_CONNECTED ? "true" : "false", WiFi.localIP().toString().c_str(), WiFi.RSSI(),
                mqttUp ? "true" : "false", sensorOk ? "true" : "false", sensor2Ok ? "true" : "false",
                isnan(tempC) ? 0.0 : tempC, isnan(humidity) ? 0.0 : humidity,
                isnan(temp2) ? 0.0 : temp2, isnan(humidity2) ? 0.0 : humidity2, (unsigned long)seq);
}

void handle(const String &l) {
  if (pemTarget.length()) {                      // receiving a certificate, "." ends it
    if (l != ".") { if (pemBuffer.length() < 3900) pemBuffer += l + "\n"; return; }
    bool ok = pemBuffer.startsWith("-----BEGIN CERTIFICATE-----") &&
              prefs.putString(pemTarget.c_str(), pemBuffer) == pemBuffer.length();
    Serial.println(ok ? "OK saved " + pemTarget : String("ERR that is not a certificate or it is too long"));
    pemTarget = pemBuffer = "";
    return;
  }
  if (l == "status") printStatus();
  else if (l == "csr") printCsr();
  else if (l == "newkey") Serial.println(makeKey() ? "OK new key made on the board" : "ERR key failed");
  else if (l == "put ca" || l == "put cert") { pemTarget = l.substring(4); pemBuffer = ""; Serial.println("READY"); }
  else if (l.startsWith("wifi\t")) {
    int b = l.indexOf('\t', 5);
    if (b < 0) { Serial.println("ERR wifi needs a name and a password"); return; }
    prefs.putString("ssid", l.substring(5, b));
    prefs.putString("pass", l.substring(b + 1));
    Serial.println("OK saved wifi");
  }
  else if (l.startsWith("gw\t")) { prefs.putString("gw", l.substring(3)); Serial.println("OK saved gateway"); }
  else if (l == "scan") {
    esp_wifi_disconnect();
    delay(200);
    int n = WiFi.scanNetworks();
    for (int i = 0; i < n; i++)
      Serial.printf("NET %s%d dBm  channel %d  security %d\n", WiFi.SSID(i) == wifiSsid ? "(saved hotspot) " : "",
                    WiFi.RSSI(i), WiFi.channel(i), (int)WiFi.encryptionType(i));
    Serial.printf("OK %d networks\n", n);
    WiFi.scanDelete();
  }
  else if (l == "attack fake") attack(1);
  else if (l == "attack topic") attack(2);
  else if (l == "attack flood") attack(3);
  else if (l == "stop") stopAttack();
  else if (l == "reboot") { Serial.println("OK restarting"); Serial.flush(); ESP.restart(); }
  else if (l.length()) Serial.println("ERR unknown command");
}

void readSerial() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n') { handle(line); line = ""; }
    else if (ch != '\r' && line.length() < 300) line += ch;
  }
}

// ---------------------------------------------------------------- main

void led() {
  static uint32_t shown = 0xFFFFFFFF;
  uint32_t c = (int32_t)(redUntil - millis()) > 0 && redUntil ? 0x500000
             : !mqttUp ? 0x000030 : !sensorOk ? 0x301800 : 0x002800;
  if (c == shown) return;
  shown = c;
  rgbLedWrite(RGB_PIN, c >> 16, (c >> 8) & 0xFF, c & 0xFF);
}

void readSensor() {
  float h = dht.readHumidity(), t = dht.readTemperature();
  bool ok = !isnan(h) && !isnan(t);
  if (ok) { tempC = t; humidity = h; }
  else Serial.println("Sensor not answering. Check the wires on 3V3, GPIO 4 and GND");
  sensorOk = ok;
  float h2 = dht2.readHumidity(), t2 = dht2.readTemperature();
  sensor2Ok = !isnan(h2) && !isnan(t2);
  if (sensor2Ok) { temp2 = t2; humidity2 = h2; }
}

void setup() {
  Serial.setRxBufferSize(4096);
  Serial.begin(115200);
  delay(300);
  pinMode(BOOT_PIN, INPUT_PULLUP);
  dht.begin();
  dht2.begin();
  prefs.begin("shadow", false);
  caPem = prefs.getString("ca", "");
  certPem = prefs.getString("cert", "");
  keyPem = prefs.getString("key", "");
  wifiSsid = prefs.getString("ssid", "");
  wifiPass = prefs.getString("pass", "");
  gwIp = prefs.getString("gw", "");
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t i) {
    wifiRefused = true;
    Serial.printf("WiFi lost or refused: %s\n", WiFi.disconnectReasonName((wifi_err_reason_t)i.wifi_sta_disconnected.reason));
  }, ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
  WiFi.onEvent([](WiFiEvent_t, WiFiEventInfo_t) {
    Serial.printf("WiFi connected, address %s\n", WiFi.localIP().toString().c_str());
  }, ARDUINO_EVENT_WIFI_STA_GOT_IP);
  WiFi.persistent(false);
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.setAutoReconnect(false);                   // keepWifi() retries at a calm pace
  configTime(0, 0, "pool.ntp.org", "time.google.com");
  xTaskCreatePinnedToCore(updateTask, "update", 12 * 1024, nullptr, 1, nullptr, 0);
  Serial.println("SHADOWHUNTER sensor ready");
  printStatus();
}

void loop() {
  readSerial();
  watchButton();
  keepWifi();
  if (WiFi.status() == WL_CONNECTED) startMqtt();

  uint32_t now = millis();
  if (now - lastSend >= SEND_EVERY_MS) {
    lastSend = now;
    readSensor();                                 // a failed read is never replaced by a made-up value
    if (sensorOk && publishReading(DEVICE_ID, tempC, humidity, 1, true))
      Serial.printf("sent %.1f C  %.1f %%  second sensor: %s\n", tempC, humidity,
                    sensor2Ok ? (String(temp2, 1) + " C").c_str() : "not answering");
  }
  if (floodUntil) {
    if ((int32_t)(floodUntil - now) <= 0) { floodUntil = 0; Serial.println("ATTACK flood ended"); }
    else if (now - lastFlood >= FLOOD_EVERY_MS) { lastFlood = now; publishReading(DEVICE_ID, tempC, humidity, 0); }
  }
  led();
  delay(2);
}
