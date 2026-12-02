/*
 * Kolektor GY-87 @ 50 Hz.
 * Sampling di core 1, kirim TCP di core 0, ring buffer ~20 detik.
 * Kalibrasi dihitung di ESP, hasil dan CSV lewat socket yang sama.
 */

#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>
#include <esp_wifi.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include <atomic>

#define SDA_PIN        8
#define SCL_PIN        9
#define VIBRATION_PIN  4
#define VIBRATION_ON   HIGH
#define VIBRATION_OFF  LOW

static constexpr int SAMPLE_HZ = 50;
static constexpr uint32_t SAMPLE_INTERVAL_US = 1000000UL / SAMPLE_HZ;
static constexpr uint32_t RB_SIZE = 1024;
static constexpr uint32_t RB_MASK = RB_SIZE - 1;

static constexpr uint8_t REG_SMPLRT_DIV = 0x19;
static constexpr uint8_t REG_CONFIG = 0x1A;
static constexpr uint8_t REG_GYRO_CONFIG = 0x1B;
static constexpr uint8_t REG_ACCEL_CONFIG = 0x1C;
static constexpr uint8_t REG_INT_PIN_CFG = 0x37;
static constexpr uint8_t REG_ACCEL_XOUT = 0x3B;
static constexpr uint8_t REG_USER_CTRL = 0x6A;
static constexpr uint8_t REG_PWR_MGMT_1 = 0x6B;
static constexpr uint8_t REG_WHO_AM_I = 0x75;

// ±8 g -> 4096 LSB/g. ±500 dps -> 65.5 LSB/(deg/s). Harus sama dengan bit FS_SEL.
static constexpr float ACCEL_LSB_TO_G = 1.0f / 4096.0f;
static constexpr float GYRO_LSB_TO_DPS = 1.0f / 65.5f;
static constexpr float HMC_LSB_TO_UT = 1.0f / 10.9f;
static constexpr float QMC_LSB_TO_UT = 1.0f / 30.0f;
static constexpr float RAD2DEG = 57.2957795f;

static constexpr float STILL_GYRO_STD_MAX = 6.0f;
static constexpr float STILL_ACC_MAG_MIN = 0.75f;
static constexpr float STILL_ACC_MAG_MAX = 1.25f;
static constexpr float MAG_RANGE_MIN_UT = 20.0f;

static const char* WIFI_SSID = "SOS-Collector";
static const char* WIFI_PASS = "soscollect";
static constexpr uint16_t TCP_PORT = 5000;
static const char* CSV_HEADER =
    "timestamp_ms,ax,ay,az,acc_mag,gx,gy,gz,roll,pitch,mx,my,mz,heading";

enum MagKind { MAG_NONE = 0, MAG_HMC, MAG_QMC };

struct Raw {
  float ax, ay, az;
  float gx, gy, gz;
  float mx, my, mz;
  bool mag_ok;
};

struct Sample {
  uint32_t t_ms;
  float ax, ay, az, acc_mag;
  float gx, gy, gz;
  float roll, pitch;
  float mx, my, mz, heading;
};

struct Calib {
  float ax_b, ay_b, az_b;
  float gx_b, gy_b, gz_b;
  float mx_b, my_b, mz_b;
};

static bool cmdEquals(const char* got, const char* word);
static size_t writeAll(WiFiClient& client, const uint8_t* data, size_t len);
static bool g_got_start = false;
static std::atomic<bool> g_session{false};

struct Link {
  WiFiClient* client;
  char cmd[24];
  size_t cmd_len;
  bool stop;

  void poll() {
    while (client->available() > 0) {
      char ch = (char)client->read();
      if (ch == '\n' || ch == '\r') {
        cmd[cmd_len] = 0;
        if (cmdEquals(cmd, "STOP")) stop = true;
        if (cmdEquals(cmd, "START")) g_got_start = true;
        cmd_len = 0;
      } else if (cmd_len + 1 < sizeof(cmd)) {
        cmd[cmd_len++] = ch;
      }
    }
  }

  bool alive() {
    poll();
    return client->connected() && !stop;
  }

  bool send(const char* text) {
    size_t n = strlen(text);
    if (writeAll(*client, (const uint8_t*)text, n) != n) return false;
    const uint8_t nl = '\n';
    return writeAll(*client, &nl, 1) == 1;
  }
};

static WiFiServer g_server(TCP_PORT);
static SemaphoreHandle_t g_i2c_mu = nullptr;
static TaskHandle_t g_sampler = nullptr;
static TaskHandle_t g_net = nullptr;

static uint8_t g_mpu_addr = 0x68;
static uint8_t g_mpu_id = 0;
static MagKind g_mag = MAG_NONE;
static float g_last_mx = 0.0f;
static float g_last_my = 0.0f;
static float g_last_mz = 0.0f;
static bool g_have_mag = false;
static Calib g_cal = {};

static Sample g_ring[RB_SIZE];
static std::atomic<uint32_t> g_head{0};
static std::atomic<uint32_t> g_tail{0};
static std::atomic<bool> g_start_stream{false};
static std::atomic<bool> g_stop_stream{false};
static std::atomic<bool> g_sampler_running{false};
static std::atomic<uint32_t> g_samples{0};
static std::atomic<uint32_t> g_sent{0};
static std::atomic<uint32_t> g_dropped{0};
static std::atomic<uint32_t> g_i2c_fail{0};
static std::atomic<uint32_t> g_mag_fail{0};
static std::atomic<uint32_t> g_late{0};
static std::atomic<uint32_t> g_max_depth{0};

static bool cmdEquals(const char* got, const char* word) {
  while (*word) {
    char c = *got++;
    char w = *word++;
    if (c >= 'a' && c <= 'z') c = (char)(c - 32);
    if (w >= 'a' && w <= 'z') w = (char)(w - 32);
    if (c != w) return false;
  }
  return *got == 0;
}

static size_t writeAll(WiFiClient& client, const uint8_t* data, size_t len) {
  size_t done = 0;
  while (done < len) {
    size_t n = client.write(data + done, len - done);
    if (n == 0) return done;
    done += n;
  }
  return done;
}

static const char* magName() {
  if (g_mag == MAG_HMC) return "HMC5883L";
  if (g_mag == MAG_QMC) return "QMC5883L";
  return "NONE";
}

static void motorOff() {
  digitalWrite(VIBRATION_PIN, VIBRATION_OFF);
}

static bool delayPolled(Link& link, uint32_t ms) {
  uint32_t t0 = millis();
  while ((uint32_t)(millis() - t0) < ms) {
    if (!link.alive()) {
      motorOff();
      return false;
    }
    vTaskDelay(pdMS_TO_TICKS(10));
  }
  return true;
}

static bool vibrate(Link& link, int on_ms, int off_ms, int count) {
  for (int i = 0; i < count; ++i) {
    digitalWrite(VIBRATION_PIN, VIBRATION_ON);
    if (!delayPolled(link, (uint32_t)on_ms)) return false;
    motorOff();
    if (i + 1 < count && !delayPolled(link, (uint32_t)off_ms)) return false;
  }
  return true;
}

static bool writeReg(uint8_t addr, uint8_t reg, uint8_t val) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  Wire.write(val);
  return Wire.endTransmission(true) == 0;
}

static bool readRegs(uint8_t addr, uint8_t reg, uint8_t* dst, size_t len) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission(true) != 0) return false;
  size_t got = Wire.requestFrom(addr, (uint8_t)len);
  if (got != len) return false;
  for (size_t i = 0; i < len; ++i) dst[i] = Wire.read();
  return true;
}

static int16_t be16(uint8_t hi, uint8_t lo) {
  return (int16_t)((uint16_t)(hi << 8) | lo);
}

static int16_t le16(uint8_t lo, uint8_t hi) {
  return (int16_t)((uint16_t)(hi << 8) | lo);
}

static bool readMagRaw(float& mx, float& my, float& mz) {
  uint8_t b[6];
  if (g_mag == MAG_HMC) {
    if (!readRegs(0x1E, 0x03, b, 6)) return false;
    // HMC5883L mengirim X, Z, Y.
    mx = be16(b[0], b[1]) * HMC_LSB_TO_UT;
    mz = be16(b[2], b[3]) * HMC_LSB_TO_UT;
    my = be16(b[4], b[5]) * HMC_LSB_TO_UT;
    return true;
  }
  if (g_mag == MAG_QMC) {
    if (!readRegs(0x0D, 0x00, b, 6)) return false;
    mx = le16(b[0], b[1]) * QMC_LSB_TO_UT;
    my = le16(b[2], b[3]) * QMC_LSB_TO_UT;
    mz = le16(b[4], b[5]) * QMC_LSB_TO_UT;
    return true;
  }
  return false;
}

static bool readRaw(Raw& out) {
  if (g_i2c_mu) xSemaphoreTake(g_i2c_mu, portMAX_DELAY);
  uint8_t b[14];
  bool ok = readRegs(g_mpu_addr, REG_ACCEL_XOUT, b, 14);
  if (ok) {
    out.ax = be16(b[0], b[1]) * ACCEL_LSB_TO_G;
    out.ay = be16(b[2], b[3]) * ACCEL_LSB_TO_G;
    out.az = be16(b[4], b[5]) * ACCEL_LSB_TO_G;
    out.gx = be16(b[8], b[9]) * GYRO_LSB_TO_DPS;
    out.gy = be16(b[10], b[11]) * GYRO_LSB_TO_DPS;
    out.gz = be16(b[12], b[13]) * GYRO_LSB_TO_DPS;
    float mx, my, mz;
    if (g_mag != MAG_NONE && readMagRaw(mx, my, mz)) {
      g_last_mx = mx;
      g_last_my = my;
      g_last_mz = mz;
      g_have_mag = true;
      out.mag_ok = true;
    } else {
      out.mag_ok = false;
    }
    out.mx = g_have_mag ? g_last_mx : 0.0f;
    out.my = g_have_mag ? g_last_my : 0.0f;
    out.mz = g_have_mag ? g_last_mz : 0.0f;
  }
  if (g_i2c_mu) xSemaphoreGive(g_i2c_mu);
  return ok;
}

static bool initMpu() {
  const uint8_t addrs[2] = {0x68, 0x69};
  for (uint8_t i = 0; i < 2; ++i) {
    uint8_t addr = addrs[i];
    uint8_t id = 0;
    if (!readRegs(addr, REG_WHO_AM_I, &id, 1)) continue;
    if (id == 0x00 || id == 0xFF) continue;
    if (!writeReg(addr, REG_PWR_MGMT_1, 0x80)) continue;
    delay(100);
    if (!writeReg(addr, REG_PWR_MGMT_1, 0x01)) continue;
    delay(50);
    // DLPF ~20 Hz, update internal 100 Hz. Pembacaan kita tetap 50 Hz.
    if (!writeReg(addr, REG_CONFIG, 0x04)) continue;
    if (!writeReg(addr, REG_SMPLRT_DIV, 9)) continue;
    if (!writeReg(addr, REG_GYRO_CONFIG, 0x08)) continue;
    if (!writeReg(addr, REG_ACCEL_CONFIG, 0x10)) continue;
    if (!writeReg(addr, REG_USER_CTRL, 0x00)) continue;
    if (!writeReg(addr, REG_INT_PIN_CFG, 0x02)) continue;
    delay(50);
    uint8_t gyro_cfg = 0;
    uint8_t accel_cfg = 0;
    if (!readRegs(addr, REG_GYRO_CONFIG, &gyro_cfg, 1) || gyro_cfg != 0x08) continue;
    if (!readRegs(addr, REG_ACCEL_CONFIG, &accel_cfg, 1) || accel_cfg != 0x10) continue;
    g_mpu_addr = addr;
    g_mpu_id = id;
    return true;
  }
  return false;
}

static bool initHmc() {
  uint8_t id[3] = {0, 0, 0};
  if (!readRegs(0x1E, 0x0A, id, 3)) return false;
  if (!writeReg(0x1E, 0x00, 0x78)) return false;
  if (!writeReg(0x1E, 0x01, 0x20)) return false;
  if (!writeReg(0x1E, 0x02, 0x00)) return false;
  Serial.printf("HMC5883L id=%c%c%c\n", id[0], id[1], id[2]);
  return true;
}

static bool initQmc() {
  if (!writeReg(0x0D, 0x0B, 0x01)) return false;
  delay(10);
  if (!writeReg(0x0D, 0x09, 0x1D)) return false;
  uint8_t ctrl = 0;
  if (!readRegs(0x0D, 0x09, &ctrl, 1) || ctrl != 0x1D) return false;
  return true;
}

static void scanI2C() {
  Serial.print("I2C scan:");
  int found = 0;
  for (uint8_t addr = 1; addr < 127; ++addr) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission(true) == 0) {
      Serial.printf(" 0x%02X", addr);
      found++;
    }
  }
  if (found == 0) Serial.print(" kosong");
  Serial.println();
}

static bool bootSensor() {
  Wire.begin(SDA_PIN, SCL_PIN, 400000);
  Wire.setTimeOut(50);
  if (!initMpu()) {
    Wire.begin(SDA_PIN, SCL_PIN, 100000);
    Wire.setTimeOut(50);
    if (!initMpu()) return false;
  }
  g_mag = MAG_NONE;
  if (initHmc()) {
    g_mag = MAG_HMC;
  } else if (initQmc()) {
    g_mag = MAG_QMC;
  }
  Serial.printf("MPU addr=0x%02X whoami=0x%02X mag=%s\n", g_mpu_addr, g_mpu_id, magName());
  return true;
}

static void waitForSensor() {
  while (!bootSensor()) {
    Serial.println("GY-87 tidak terbaca. Cek SDA=8 SCL=9, VCC 3V3, GND.");
    scanI2C();
    for (int i = 0; i < 5; ++i) {
      digitalWrite(VIBRATION_PIN, VIBRATION_ON);
      delay(160);
      motorOff();
      delay(160);
    }
    delay(600);
  }
}

static Sample makeSample(const Raw& raw, uint32_t t_ms) {
  Sample s;
  s.t_ms = t_ms;
  s.ax = raw.ax - g_cal.ax_b;
  s.ay = raw.ay - g_cal.ay_b;
  s.az = raw.az - g_cal.az_b;
  s.gx = raw.gx - g_cal.gx_b;
  s.gy = raw.gy - g_cal.gy_b;
  s.gz = raw.gz - g_cal.gz_b;
  s.mx = raw.mx - g_cal.mx_b;
  s.my = raw.my - g_cal.my_b;
  s.mz = raw.mz - g_cal.mz_b;
  s.acc_mag = sqrtf(s.ax * s.ax + s.ay * s.ay + s.az * s.az);
  s.roll = atan2f(s.ay, s.az) * RAD2DEG;
  s.pitch = atan2f(-s.ax, sqrtf(s.ay * s.ay + s.az * s.az)) * RAD2DEG;
  s.heading = atan2f(s.my, s.mx) * RAD2DEG;
  if (s.heading < 0.0f) s.heading += 360.0f;
  return s;
}

static void rbReset() {
  g_head.store(0, std::memory_order_relaxed);
  g_tail.store(0, std::memory_order_relaxed);
}

static uint32_t rbDepth() {
  uint32_t h = g_head.load(std::memory_order_acquire);
  uint32_t t = g_tail.load(std::memory_order_acquire);
  return (h + RB_SIZE - t) & RB_MASK;
}

static bool rbPush(const Sample& s) {
  uint32_t h = g_head.load(std::memory_order_relaxed);
  uint32_t next = (h + 1) & RB_MASK;
  if (next == g_tail.load(std::memory_order_acquire)) return false;
  g_ring[h] = s;
  g_head.store(next, std::memory_order_release);
  uint32_t depth = (next + RB_SIZE - g_tail.load(std::memory_order_relaxed)) & RB_MASK;
  uint32_t prev = g_max_depth.load(std::memory_order_relaxed);
  if (depth > prev) g_max_depth.store(depth, std::memory_order_relaxed);
  return true;
}

static bool rbPop(Sample& s) {
  uint32_t t = g_tail.load(std::memory_order_relaxed);
  if (t == g_head.load(std::memory_order_acquire)) return false;
  s = g_ring[t];
  g_tail.store((t + 1) & RB_MASK, std::memory_order_release);
  return true;
}

static bool waitUntil(uint32_t target_us) {
  for (;;) {
    if (g_stop_stream.load(std::memory_order_acquire)) return false;
    int32_t remain = (int32_t)(target_us - micros());
    if (remain <= 0) return true;
    if (remain > 2000) {
      uint32_t ms = (uint32_t)(remain - 1000) / 1000;
      if (ms > 0) vTaskDelay(pdMS_TO_TICKS(ms));
    } else {
      while ((int32_t)(target_us - micros()) > 0) {
        if (g_stop_stream.load(std::memory_order_relaxed)) return false;
      }
      return true;
    }
  }
}

static void runSampling() {
  uint32_t next_us = micros();
  while (!g_stop_stream.load(std::memory_order_acquire)) {
    Raw raw;
    if (!readRaw(raw)) {
      g_i2c_fail.fetch_add(1, std::memory_order_relaxed);
    } else {
      if (g_mag != MAG_NONE && !raw.mag_ok) {
        g_mag_fail.fetch_add(1, std::memory_order_relaxed);
      }
      Sample sample = makeSample(raw, millis());
      if (rbPush(sample)) g_samples.fetch_add(1, std::memory_order_relaxed);
      else g_dropped.fetch_add(1, std::memory_order_relaxed);
    }

    next_us += SAMPLE_INTERVAL_US;
    if ((int32_t)(micros() - next_us) > (int32_t)SAMPLE_INTERVAL_US) {
      g_late.fetch_add(1, std::memory_order_relaxed);
      next_us = micros() + SAMPLE_INTERVAL_US;
      if (!waitUntil(next_us)) break;
      continue;
    }
    if (!waitUntil(next_us)) break;
  }
}

static void samplerTask(void*) {
  for (;;) {
    if (!g_start_stream.load(std::memory_order_acquire)) {
      vTaskDelay(pdMS_TO_TICKS(5));
      continue;
    }
    g_start_stream.store(false, std::memory_order_relaxed);
    g_sampler_running.store(true, std::memory_order_release);
    runSampling();
    motorOff();
    g_sampler_running.store(false, std::memory_order_release);
  }
}

static void resetStats() {
  g_samples.store(0, std::memory_order_relaxed);
  g_sent.store(0, std::memory_order_relaxed);
  g_dropped.store(0, std::memory_order_relaxed);
  g_i2c_fail.store(0, std::memory_order_relaxed);
  g_mag_fail.store(0, std::memory_order_relaxed);
  g_late.store(0, std::memory_order_relaxed);
  g_max_depth.store(0, std::memory_order_relaxed);
}

static bool collectN(Link& link, int want, uint32_t timeout_ms, void (*fn)(const Raw&)) {
  int good = 0;
  uint32_t t0 = millis();
  TickType_t wake = xTaskGetTickCount();
  while (good < want && (uint32_t)(millis() - t0) < timeout_ms) {
    vTaskDelayUntil(&wake, pdMS_TO_TICKS(1000 / SAMPLE_HZ));
    if (!link.alive()) return false;
    Raw raw;
    if (!readRaw(raw)) continue;
    fn(raw);
    good++;
  }
  return good >= (want * 4) / 5;
}

struct StillAcc {
  int n;
  double ax, ay, az;
  int gn;
  float gmean[3];
  float gm2[3];
};

static StillAcc g_still;

static void stillReset() {
  g_still.n = 0;
  g_still.ax = g_still.ay = g_still.az = 0.0;
  g_still.gn = 0;
  for (int i = 0; i < 3; ++i) {
    g_still.gmean[i] = 0.0f;
    g_still.gm2[i] = 0.0f;
  }
}

static void stillAdd(const Raw& raw) {
  g_still.n++;
  g_still.ax += raw.ax;
  g_still.ay += raw.ay;
  g_still.az += raw.az;
  float g[3] = {raw.gx, raw.gy, raw.gz};
  g_still.gn++;
  for (int i = 0; i < 3; ++i) {
    float d = g[i] - g_still.gmean[i];
    g_still.gmean[i] += d / (float)g_still.gn;
    g_still.gm2[i] += d * (g[i] - g_still.gmean[i]);
  }
}

static float stillStd(int axis) {
  if (g_still.gn < 2) return 0.0f;
  return sqrtf(g_still.gm2[axis] / (float)g_still.gn);
}

struct MagSpan {
  int n;
  float mn[3];
  float mx[3];
};

static MagSpan g_span;

static void spanReset() {
  g_span.n = 0;
  for (int i = 0; i < 3; ++i) {
    g_span.mn[i] = 1.0e9f;
    g_span.mx[i] = -1.0e9f;
  }
}

static void spanAdd(const Raw& raw) {
  if (g_mag != MAG_NONE && !raw.mag_ok) return;
  float v[3] = {raw.mx, raw.my, raw.mz};
  g_span.n++;
  for (int i = 0; i < 3; ++i) {
    if (v[i] < g_span.mn[i]) g_span.mn[i] = v[i];
    if (v[i] > g_span.mx[i]) g_span.mx[i] = v[i];
  }
}

static bool runCalibration(Link& link) {
  g_cal = {};
  char line[320];

  if (!link.send("# CAL_STILL Tahan pergelangan DIAM. Jangan digerakkan sampai fase ini selesai.")) {
    return false;
  }
  if (!vibrate(link, 80, 90, 3)) return false;
  motorOff();
  if (!delayPolled(link, 350)) return false;

  bool still_ok = false;
  for (int attempt = 0; attempt < 2 && !still_ok; ++attempt) {
    if (attempt > 0) {
      if (!link.send("# CAL_STILL_RETRY Masih ada gerak. Tahan diam lagi.")) return false;
      if (!vibrate(link, 80, 90, 3)) return false;
      motorOff();
      if (!delayPolled(link, 350)) return false;
    }
    stillReset();
    if (!collectN(link, 100, 3000, stillAdd)) return false;
    if (g_still.n < 80) {
      link.send("# CAL_FAIL Sampel diam kurang. Cek sensor.");
      return false;
    }
    float sx = stillStd(0);
    float sy = stillStd(1);
    float sz = stillStd(2);
    still_ok = sx <= STILL_GYRO_STD_MAX && sy <= STILL_GYRO_STD_MAX && sz <= STILL_GYRO_STD_MAX;
    g_cal.gx_b = g_still.gmean[0];
    g_cal.gy_b = g_still.gmean[1];
    g_cal.gz_b = g_still.gmean[2];

    float ax = (float)(g_still.ax / g_still.n);
    float ay = (float)(g_still.ay / g_still.n);
    float az = (float)(g_still.az / g_still.n);
    float amag = sqrtf(ax * ax + ay * ay + az * az);
    if (amag >= STILL_ACC_MAG_MIN && amag <= STILL_ACC_MAG_MAX) {
      g_cal.ax_b = ax - ax / amag;
      g_cal.ay_b = ay - ay / amag;
      g_cal.az_b = az - az / amag;
    } else {
      g_cal.ax_b = g_cal.ay_b = g_cal.az_b = 0.0f;
      if (!link.send("# CAL_STILL_WARN Magnitudo aksel tidak dekat 1 g. Bias aksel tidak dipakai.")) {
        return false;
      }
    }

    snprintf(line, sizeof(line),
             "# CAL_STILL_RESULT ok=%s std_dps=%.2f,%.2f,%.2f gyro_bias=%.3f,%.3f,%.3f accel_bias=%.4f,%.4f,%.4f",
             still_ok ? "1" : "0", sx, sy, sz,
             g_cal.gx_b, g_cal.gy_b, g_cal.gz_b,
             g_cal.ax_b, g_cal.ay_b, g_cal.az_b);
    if (!link.send(line)) return false;
  }
  if (!still_ok) {
    if (!link.send("# CAL_STILL_WARN Gyro masih bergerak. Bias gyro tetap dipakai dari percobaan terakhir.")) {
      return false;
    }
  }

  if (g_mag == MAG_NONE) {
    if (!link.send("# CAL_MAG_WARN Magnetometer tidak ada. mx my mz heading = 0.")) return false;
    return link.send("# CAL_OK");
  }

  if (!link.send("# CAL_MAG Putar pergelangan PELAN membentuk lingkaran. Mulai setelah getar panjang.")) return false;
  if (!vibrate(link, 450, 0, 1)) return false;
  motorOff();
  if (!delayPolled(link, 250)) return false;

  spanReset();
  if (!collectN(link, 300, 8000, spanAdd)) return false;
  float rx = g_span.mx[0] - g_span.mn[0];
  float ry = g_span.mx[1] - g_span.mn[1];
  float rz = g_span.mx[2] - g_span.mn[2];
  bool mag_ok = g_span.n >= 200 && rx >= MAG_RANGE_MIN_UT && ry >= MAG_RANGE_MIN_UT;
  if (mag_ok) {
    g_cal.mx_b = 0.5f * (g_span.mx[0] + g_span.mn[0]);
    g_cal.my_b = 0.5f * (g_span.mx[1] + g_span.mn[1]);
    g_cal.mz_b = 0.5f * (g_span.mx[2] + g_span.mn[2]);
  } else {
    g_cal.mx_b = g_cal.my_b = g_cal.mz_b = 0.0f;
    if (!link.send("# CAL_MAG_WARN Putaran kurang. Offset kompas tidak dipakai.")) return false;
  }
  snprintf(line, sizeof(line),
           "# CAL_MAG_RESULT ok=%s range_uT=%.1f,%.1f,%.1f offset_uT=%.2f,%.2f,%.2f",
           mag_ok ? "1" : "0", rx, ry, rz, g_cal.mx_b, g_cal.my_b, g_cal.mz_b);
  if (!link.send(line)) return false;
  return link.send("# CAL_OK");
}

static int sendBatch(WiFiClient& client) {
  static char batch[4096];
  static char one[200];
  static Sample tmp[20];
  int n = 0;
  while (n < 20 && rbPop(tmp[n])) n++;
  if (n == 0) return 0;

  size_t len = 0;
  int formatted = 0;
  for (int i = 0; i < n; ++i) {
    const Sample& s = tmp[i];
    int w = snprintf(
        one, sizeof(one),
        "%lu,%.3f,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f\n",
        (unsigned long)s.t_ms, s.ax, s.ay, s.az, s.acc_mag,
        s.gx, s.gy, s.gz, s.roll, s.pitch, s.mx, s.my, s.mz, s.heading);
    if (w <= 0 || w >= (int)sizeof(one)) continue;
    if (len + (size_t)w >= sizeof(batch)) break;
    memcpy(batch + len, one, (size_t)w);
    len += (size_t)w;
    formatted++;
  }
  if (formatted == 0 || len == 0) return -1;
  size_t wrote = writeAll(client, (const uint8_t*)batch, len);
  uint32_t lines = 0;
  for (size_t i = 0; i < wrote; ++i) {
    if (batch[i] == '\n') lines++;
  }
  if (lines > 0) g_sent.fetch_add(lines, std::memory_order_relaxed);
  if (wrote != len) return -1;
  return (int)lines;
}

static void formatStat(char* buf, size_t n) {
  uint32_t samples = g_samples.load(std::memory_order_relaxed);
  uint32_t sent_n = g_sent.load(std::memory_order_relaxed);
  uint32_t unsent = (samples >= sent_n) ? (samples - sent_n) : 0;
  snprintf(buf, n,
           "# STAT samples=%lu sent=%lu dropped=%lu unsent=%lu i2c_fail=%lu mag_fail=%lu late=%lu max_depth=%lu",
           (unsigned long)samples,
           (unsigned long)sent_n,
           (unsigned long)g_dropped.load(std::memory_order_relaxed),
           (unsigned long)unsent,
           (unsigned long)g_i2c_fail.load(std::memory_order_relaxed),
           (unsigned long)g_mag_fail.load(std::memory_order_relaxed),
           (unsigned long)g_late.load(std::memory_order_relaxed),
           (unsigned long)g_max_depth.load(std::memory_order_relaxed));
}

static void runStream(Link& link) {
  rbReset();
  resetStats();
  g_stop_stream.store(false, std::memory_order_relaxed);
  g_start_stream.store(true, std::memory_order_release);

  uint32_t wait_run = millis();
  while (!g_sampler_running.load(std::memory_order_acquire)) {
    if ((uint32_t)(millis() - wait_run) > 500) {
      g_start_stream.store(false, std::memory_order_relaxed);
      g_stop_stream.store(true, std::memory_order_release);
      Serial.println("Sampler tidak jalan.");
      return;
    }
    vTaskDelay(pdMS_TO_TICKS(1));
  }

  uint32_t last_log = millis();
  bool failed = false;
  while (link.client->connected() && !link.stop) {
    link.poll();
    if (link.stop) break;
    int n = sendBatch(*link.client);
    if (n < 0) {
      failed = true;
      break;
    }
    if (n == 0) vTaskDelay(pdMS_TO_TICKS(4));
    if ((uint32_t)(millis() - last_log) >= 1000) {
      if (Serial.availableForWrite() > 120) {
        Serial.printf("rekam samples=%lu sent=%lu dropped=%lu late=%lu depth=%lu\n",
                      (unsigned long)g_samples.load(),
                      (unsigned long)g_sent.load(),
                      (unsigned long)g_dropped.load(),
                      (unsigned long)g_late.load(),
                      (unsigned long)rbDepth());
      }
      last_log = millis();
    }
  }

  g_stop_stream.store(true, std::memory_order_release);
  uint32_t t0 = millis();
  while (g_sampler_running.load(std::memory_order_acquire) && (uint32_t)(millis() - t0) < 1000) {
    vTaskDelay(pdMS_TO_TICKS(5));
  }
  if (!failed && link.client->connected()) {
    while (sendBatch(*link.client) > 0) {}
  }

  char stat[240];
  formatStat(stat, sizeof(stat));
  if (link.client->connected()) link.send(stat);
  Serial.println(stat);
}

static void handleSession(WiFiClient& client) {
  struct Busy {
    Busy() { g_session.store(true, std::memory_order_release); }
    ~Busy() { g_session.store(false, std::memory_order_release); }
  } busy;

  client.setNoDelay(true);
  // Jangan panggil setTimeout() di sini. Core ESP32 2.x mengartikannya sebagai detik,
  // core 3.x sebagai milidetik. Pembaca Python sudah jalan sebelum START, jadi jendela TCP tetap terbuka.
  Link link;
  link.client = &client;
  link.cmd_len = 0;
  link.cmd[0] = 0;
  link.stop = false;
  g_got_start = false;

  char hello[192];
  snprintf(hello, sizeof(hello),
           "# HELLO device=wristband-01 fw=collector-1.0 rate_hz=%d mpu=0x%02X whoami=0x%02X mag=%s",
           SAMPLE_HZ, g_mpu_addr, g_mpu_id, magName());
  if (!link.send(hello)) {
    client.stop();
    return;
  }
  if (!link.send("# READY Kirim START. Getar 3x = diam, getar panjang = putar, getar 2x = rekam.")) {
    client.stop();
    return;
  }
  Serial.println("Client terhubung, menunggu START.");

  uint32_t last_preview = 0;
  while (client.connected() && !g_got_start && !link.stop) {
    link.poll();
    uint32_t now = millis();
    if ((uint32_t)(now - last_preview) > 500) {
      Raw raw;
      if (readRaw(raw) && Serial.availableForWrite() > 96) {
        Serial.printf("preview ax=%.3f ay=%.3f az=%.3f gx=%.2f gy=%.2f gz=%.2f mx=%.1f my=%.1f mz=%.1f\n",
                      raw.ax, raw.ay, raw.az, raw.gx, raw.gy, raw.gz, raw.mx, raw.my, raw.mz);
      }
      last_preview = now;
    }
    vTaskDelay(pdMS_TO_TICKS(10));
  }

  if (g_got_start && client.connected() && !link.stop) {
    Serial.println("START, kalibrasi.");
    if (runCalibration(link) && link.alive()) {
      if (vibrate(link, 70, 70, 2) && delayPolled(link, 300) && link.send("# STREAM_START") && link.send(CSV_HEADER)) {
        Serial.println("Rekam 50 Hz.");
        runStream(link);
      }
    } else if (client.connected() && !link.stop) {
      link.send("# CAL_FAIL Kalibrasi gagal.");
    } else if (link.stop) {
      link.send("# CAL_ABORT");
    }
  }

  g_stop_stream.store(true, std::memory_order_release);
  uint32_t t0 = millis();
  while (g_sampler_running.load(std::memory_order_acquire) && (uint32_t)(millis() - t0) < 1000) {
    vTaskDelay(pdMS_TO_TICKS(5));
  }
  if (g_sampler_running.load(std::memory_order_acquire)) {
    Serial.println("Sampler macet, restart.");
    delay(50);
    ESP.restart();
  }
  motorOff();
  client.stop();
  Serial.println("Client selesai.");
}

static void startWifi() {
  const IPAddress ip(192, 168, 4, 1);
  const IPAddress gw(192, 168, 4, 1);
  const IPAddress mask(255, 255, 255, 0);
  WiFi.persistent(false);
  WiFi.mode(WIFI_AP);
  WiFi.setSleep(false);
  WiFi.softAPConfig(ip, gw, mask);
  while (!WiFi.softAP(WIFI_SSID, WIFI_PASS, 6, 0, 1)) {
    Serial.println("Hotspot gagal, coba lagi.");
    delay(500);
  }
  WiFi.softAPConfig(ip, gw, mask);
  esp_wifi_set_ps(WIFI_PS_NONE);
  WiFi.setTxPower(WIFI_POWER_15dBm);
  g_server.begin();
  g_server.setNoDelay(true);
  Serial.printf("Hotspot %s  password %s\n", WIFI_SSID, WIFI_PASS);
  Serial.printf("IP %s  port %u\n", WiFi.softAPIP().toString().c_str(), TCP_PORT);
  Serial.println("Jalankan: python collect_wifi.py");
}

static void netTask(void*) {
  for (;;) {
    WiFiClient client = g_server.available();
    if (!client) {
      vTaskDelay(pdMS_TO_TICKS(20));
      continue;
    }
    if (!client.connected()) {
      client.stop();
      vTaskDelay(pdMS_TO_TICKS(20));
      continue;
    }
    handleSession(client);
  }
}

static void previewIdle() {
  static uint32_t last = 0;
  if (g_session.load(std::memory_order_acquire)) return;
  if (g_sampler_running.load(std::memory_order_acquire)) return;
  uint32_t now = millis();
  if ((uint32_t)(now - last) < 1000) return;
  last = now;
  Raw raw;
  if (!readRaw(raw)) return;
  if (Serial.availableForWrite() < 96) return;
  Serial.printf("siaga ax=%.3f ay=%.3f az=%.3f gx=%.2f gy=%.2f gz=%.2f\n",
                raw.ax, raw.ay, raw.az, raw.gx, raw.gy, raw.gz);
}

void collectorSetup() {
  pinMode(VIBRATION_PIN, OUTPUT);
  motorOff();
  Serial.begin(115200);
  Serial.setTxTimeoutMs(0);
  delay(400);
  Serial.println("SOS collector-1.0");

  g_i2c_mu = xSemaphoreCreateMutex();
  waitForSensor();
  digitalWrite(VIBRATION_PIN, VIBRATION_ON);
  delay(100);
  motorOff();

  startWifi();

  xTaskCreatePinnedToCore(samplerTask, "sampler", 8192, nullptr, 8, &g_sampler, 1);
  xTaskCreatePinnedToCore(netTask, "net", 12288, nullptr, 2, &g_net, 0);
  if (!g_sampler || !g_net) {
    Serial.println("Task gagal dibuat.");
    while (true) delay(1000);
  }
}

void collectorLoop() {
  previewIdle();
  vTaskDelay(pdMS_TO_TICKS(200));
}
