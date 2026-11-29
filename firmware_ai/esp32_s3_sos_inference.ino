/*
 * Smart SOS Gesture Wristband — Contoh Integrasi TinyML di ESP32-S3 SuperMini
 *
 * Fitur:
 *  - Sampling BMI160 @ 50 Hz (interval 20 ms)
 *  - Sliding window 2.0 detik (100 sampel), stride 1.0 detik (50 sampel, 50% overlap)
 *  - Ekstraksi 34 fitur ringan (`sos_features.h`)
 *  - Inferensi Random Forest zero-dependency (`sos_model.h`)
 *  - Cooldown 10 detik anti-spam notifikasi
 *  - Verifikasi sekunder Heartbeat (BPM) -> urgency NORMAL / HIGH / CRITICAL
 *  - Format JSON siap publish ke MQTT (sesuai kontrak Divisi Fullstack)
 */

#include <Arduino.h>
#include <Wire.h>
#include "sos_features.h"
#include "sos_model.h"

// Pin hardware (sesuaikan dengan skematik Fritzing Divisi Engineer)
constexpr int PIN_I2C_SDA = 8;
constexpr int PIN_I2C_SCL = 9;
constexpr int PIN_LED_SOS = 2;
constexpr int PIN_BUZZER  = 3;

constexpr uint32_t SAMPLE_INTERVAL_US = 20000;  // 50 Hz
constexpr uint32_t SOS_COOLDOWN_MS    = 10000;  // 10 detik
constexpr const char* DEVICE_ID       = "wristband-01";

// Ring buffer 100 sampel (2.0 detik)
float buf_ax[SOS_WINDOW_SIZE];
float buf_ay[SOS_WINDOW_SIZE];
float buf_az[SOS_WINDOW_SIZE];
float buf_gx[SOS_WINDOW_SIZE];
float buf_gy[SOS_WINDOW_SIZE];
float buf_gz[SOS_WINDOW_SIZE];

// Linear buffer untuk ekstraksi fitur berurutan (oldest -> newest)
float win_ax[SOS_WINDOW_SIZE];
float win_ay[SOS_WINDOW_SIZE];
float win_az[SOS_WINDOW_SIZE];
float win_gx[SOS_WINDOW_SIZE];
float win_gy[SOS_WINDOW_SIZE];
float win_gz[SOS_WINDOW_SIZE];

size_t write_idx = 0;
size_t total_samples = 0;
uint32_t last_sample_us = 0;
uint32_t last_sos_ms = 0;

// Stub baca BMI160 — ganti dengan driver BMI160 Divisi Engineer
bool readBMI160(float& ax, float& ay, float& az, float& gx, float& gy, float& gz) {
  ax = 0.0f; ay = 0.0f; az = 1.0f;
  gx = 0.0f; gy = 0.0f; gz = 0.0f;
  return true;
}

// Stub baca Heartbeat (BPM) — ganti dengan pembacaan sensor PPG Divisi Engineer
void readHeartbeat(int& bpm, bool& bpm_valid) {
  bpm = 82;
  bpm_valid = true;
}

void triggerLocalAlert() {
  digitalWrite(PIN_LED_SOS, HIGH);
  tone(PIN_BUZZER, 2500, 800);  // Bunyi buzzer 800 ms
}

void publishMqttPayload(bool sos_detected, float confidence, float inference_ms, int bpm, bool bpm_valid) {
  const char* urgency = sos_compute_urgency(sos_detected, bpm, bpm_valid);
  const char* gesture = sos_detected ? "triple_wrist_twist" : "none";

  char payload[320];
  snprintf(
      payload, sizeof(payload),
      "{\"device_id\":\"%s\",\"timestamp_ms\":%lu,\"sos_detected\":%s,"
      "\"gesture\":\"%s\",\"confidence\":%.3f,\"urgency\":\"%s\","
      "\"bpm\":%d,\"bpm_valid\":%s,\"inference_ms\":%.2f,\"model_version\":\"%s\"}",
      DEVICE_ID,
      millis(),
      sos_detected ? "true" : "false",
      gesture,
      confidence,
      urgency,
      bpm,
      bpm_valid ? "true" : "false",
      inference_ms,
      SOS_MODEL_VERSION
  );

  // Ganti Serial.println dengan mqttClient.publish("smart-sos/device/wristband-01/alert", payload);
  Serial.println(payload);
}

void copyOrderedWindow() {
  for (size_t i = 0; i < SOS_WINDOW_SIZE; ++i) {
    size_t idx = (write_idx + i) % SOS_WINDOW_SIZE;
    win_ax[i] = buf_ax[idx];
    win_ay[i] = buf_ay[idx];
    win_az[i] = buf_az[idx];
    win_gx[i] = buf_gx[idx];
    win_gy[i] = buf_gy[idx];
    win_gz[i] = buf_gz[idx];
  }
}

void setup() {
  Serial.begin(115200);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  pinMode(PIN_LED_SOS, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_LED_SOS, LOW);

  // TODO Engineer: Inisialisasi BMI160 (±8g, ±500 dps, 50 Hz), Sensor Heartbeat, Wi-Fi, dan MQTT
  last_sample_us = micros();
}

void loop() {
  uint32_t now_us = micros();
  if ((uint32_t)(now_us - last_sample_us) < SAMPLE_INTERVAL_US) {
    return;
  }
  last_sample_us += SAMPLE_INTERVAL_US;

  float ax, ay, az, gx, gy, gz;
  if (!readBMI160(ax, ay, az, gx, gy, gz)) {
    return;
  }

  buf_ax[write_idx] = ax;
  buf_ay[write_idx] = ay;
  buf_az[write_idx] = az;
  buf_gx[write_idx] = gx;
  buf_gy[write_idx] = gy;
  buf_gz[write_idx] = gz;
  write_idx = (write_idx + 1) % SOS_WINDOW_SIZE;
  total_samples++;

  // Jalankan inferensi setiap 50 sampel (1.0 detik) setelah buffer penuh (100 sampel)
  if (total_samples >= SOS_WINDOW_SIZE && (total_samples % SOS_STEP_SIZE == 0)) {
    copyOrderedWindow();

    uint32_t t0 = micros();
    float features[SOS_NUM_FEATURES];
    sos_extract_features(win_ax, win_ay, win_az, win_gx, win_gy, win_gz, SOS_WINDOW_SIZE, features);
    float prob_sos = sos_predict_proba(features);
    bool is_sos = (prob_sos >= SOS_PROB_THRESHOLD);
    float inference_ms = (float)(micros() - t0) / 1000.0f;

    uint32_t now_ms = millis();
    if (is_sos && (now_ms - last_sos_ms >= SOS_COOLDOWN_MS || last_sos_ms == 0)) {
      last_sos_ms = now_ms;
      triggerLocalAlert();

      int bpm = 0;
      bool bpm_valid = false;
      readHeartbeat(bpm, bpm_valid);
      publishMqttPayload(true, prob_sos, inference_ms, bpm, bpm_valid);
    } else if (!is_sos) {
      digitalWrite(PIN_LED_SOS, LOW);
    }
  }
}
