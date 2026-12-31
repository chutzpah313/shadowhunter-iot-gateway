// Signed firmware updates over mutual TLS.
//
// The gateway offers /updates/manifest.txt: line 1 is a signature in hex, the rest is what was signed:
//   version=3
//   size=1038352
//   sha256=...
// An update is installed only if the signature is ours, the version is newer than anything this board
// has run, and the downloaded file matches the signed hash. If the new version cannot reach the broker,
// the next restart goes back to the old one.
#pragma once
#include "esp_http_client.h"
#include "esp_ota_ops.h"
#include "mbedtls/sha256.h"
#include "version.h"
#include "update_key.h"

static const int UPDATE_PORT = 18443;                   // relay on the laptop, which passes on to 8443
static const uint32_t UPDATE_EVERY_MS = 10000;

static portMUX_TYPE noteLock = portMUX_INITIALIZER_UNLOCKED;
static char updateNote[64] = "";                         // sent once with the next reading

void setNote(const char *text) {
  portENTER_CRITICAL(&noteLock);
  strlcpy(updateNote, text, sizeof(updateNote));
  portEXIT_CRITICAL(&noteLock);
  Serial.printf("UPDATE %s\n", text);
}

// Arduino marks a new version as good at once by default. We decide that ourselves in confirmVersion().
extern "C" bool verifyRollbackLater() { return true; }

void confirmVersion() {                                  // called once the broker accepted this version
  esp_ota_img_states_t state;
  bool fresh = esp_ota_get_state_partition(esp_ota_get_running_partition(), &state) == ESP_OK &&
               state == ESP_OTA_IMG_PENDING_VERIFY;
  if (fresh && esp_ota_mark_app_valid_cancel_rollback() != ESP_OK) return;
  if (prefs.getUInt("fwmin", 0) < FW_VERSION) prefs.putUInt("fwmin", FW_VERSION);
  if (fresh) { char t[64]; snprintf(t, sizeof(t), "installed version %d", FW_VERSION); setNote(t); }
}

esp_http_client_handle_t openUpdate(const char *path, int64_t &length) {
  static String host;
  host = gwIp.isEmpty() ? WiFi.gatewayIP().toString() : gwIp;
  esp_http_client_config_t c = {};
  c.host = host.c_str();
  c.port = UPDATE_PORT;
  c.path = path;
  c.transport_type = HTTP_TRANSPORT_OVER_SSL;
  c.cert_pem = caPem.c_str();
  c.client_cert_pem = certPem.c_str();
  c.client_key_pem = keyPem.c_str();
  c.common_name = GATEWAY_NAME;
  c.timeout_ms = 8000;
  c.buffer_size = 2048;
  esp_http_client_handle_t h = esp_http_client_init(&c);
  if (!h) return nullptr;
  if (esp_http_client_open(h, 0) == ESP_OK) {
    length = esp_http_client_fetch_headers(h);
    if (esp_http_client_get_status_code(h) == 200) return h;
  }
  esp_http_client_cleanup(h);
  return nullptr;
}

bool signedByUs(const String &body, const String &hex) {
  uint8_t sig[MBEDTLS_PK_SIGNATURE_MAX_SIZE], hash[32];
  size_t n = hex.length() / 2;
  if (hex.length() % 2 || n < 8 || n > sizeof(sig)) return false;
  for (size_t i = 0; i < n; i++) {
    if (!isxdigit(hex[2 * i]) || !isxdigit(hex[2 * i + 1])) return false;
    sig[i] = strtoul(hex.substring(2 * i, 2 * i + 2).c_str(), nullptr, 16);
  }
  mbedtls_sha256((const uint8_t *)body.c_str(), body.length(), hash, 0);
  mbedtls_pk_context pk;
  mbedtls_pk_init(&pk);
  bool ok = mbedtls_pk_parse_public_key(&pk, (const uint8_t *)UPDATE_KEY, sizeof(UPDATE_KEY)) == 0 &&
            mbedtls_pk_verify(&pk, MBEDTLS_MD_SHA256, hash, sizeof(hash), sig, n) == 0;
  mbedtls_pk_free(&pk);
  return ok;
}

String field(const String &body, const char *name) {
  int a = body.indexOf(String(name) + "=");
  if (a < 0 || (a && body[a - 1] != '\n')) return "";
  a += strlen(name) + 1;
  int b = body.indexOf('\n', a);
  return b < 0 ? "" : body.substring(a, b);
}

// Returns an error text, or nullptr when the new version is ready to start.
const char *download(size_t size, const String &sha) {
  const esp_partition_t *slot = esp_ota_get_next_update_partition(nullptr);
  if (!slot || size < 100000 || size > slot->size) return "refused: wrong size";
  int64_t length = 0;
  esp_http_client_handle_t h = openUpdate("/updates/firmware.bin", length);
  if (!h) return "failed: no download";
  esp_ota_handle_t ota = 0;
  if (esp_ota_begin(slot, OTA_WITH_SEQUENTIAL_WRITES, &ota) != ESP_OK) { esp_http_client_cleanup(h); return "failed: no space"; }
  static uint8_t buf[2048];
  mbedtls_sha256_context sc;
  mbedtls_sha256_init(&sc);
  mbedtls_sha256_starts(&sc, 0);
  size_t got = 0;
  bool written = true;
  while (got <= size) {
    int n = esp_http_client_read(h, (char *)buf, sizeof(buf));
    if (n <= 0) break;
    mbedtls_sha256_update(&sc, buf, n);
    got += n;
    if (got > size || esp_ota_write(ota, buf, n) != ESP_OK) { written = false; break; }
    delay(1);
  }
  uint8_t hash[32];
  char hex[65];
  mbedtls_sha256_finish(&sc, hash);
  mbedtls_sha256_free(&sc);
  esp_http_client_cleanup(h);
  for (int i = 0; i < 32; i++) sprintf(hex + 2 * i, "%02x", hash[i]);
  if (got < size) { esp_ota_abort(ota); return "failed: download stopped"; }
  if (!written || sha != hex) { esp_ota_abort(ota); return "refused: file was changed"; }
  if (esp_ota_end(ota) != ESP_OK) return "refused: not a valid program";
  if (esp_ota_set_boot_partition(slot) != ESP_OK) return "failed: could not switch";
  return nullptr;
}

void checkUpdate() {
  static String done;                                    // the offer already dealt with
  int64_t length = 0;
  esp_http_client_handle_t h = openUpdate("/updates/manifest.txt", length);
  if (!h) return;                                        // nothing offered
  char raw[600];
  int n = esp_http_client_read_response(h, raw, sizeof(raw) - 1);
  esp_http_client_cleanup(h);
  if (n <= 0) return;
  raw[n] = 0;
  String text(raw);
  if (text == done) return;
  int cut = text.indexOf('\n');
  String body = cut < 0 ? "" : text.substring(cut + 1);
  char note[64];
  if (cut < 0 || !signedByUs(body, text.substring(0, cut))) { done = text; setNote("refused: not signed by us"); return; }
  long version = field(body, "version").toInt();
  if (version == FW_VERSION) { done = text; return; }
  if (version < FW_VERSION || version < (long)prefs.getUInt("fwmin", 0)) {
    done = text;
    snprintf(note, sizeof(note), "refused: version %ld is older than %d", version, FW_VERSION);
    setNote(note);
    return;
  }
  Serial.printf("UPDATE downloading version %ld\n", version);
  const char *problem = download(field(body, "size").toInt(), field(body, "sha256"));
  if (problem) {
    if (!strncmp(problem, "refused", 7)) done = text;    // a broken download is tried again
    setNote(problem);
    return;
  }
  Serial.printf("UPDATE version %ld is genuine. Restarting\n", version);
  Serial.flush();
  delay(300);
  ESP.restart();
}

void updateTask(void *) {
  bool confirmed = false;
  for (;;) {
    delay(UPDATE_EVERY_MS);
    if (!mqttUp) continue;
    if (!confirmed) { confirmVersion(); confirmed = true; }
    checkUpdate();
  }
}
