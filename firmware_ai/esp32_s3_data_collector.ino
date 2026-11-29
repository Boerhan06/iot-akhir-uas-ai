/*
 * Smart SOS Gesture Wristband — Firmware Data Collector (Contoh untuk Divisi Engineer)
 * Target: ESP32-S3 SuperMini + BMI160 (I2C)
 *
 * Mencetak data 6-axis IMU tepat 50 Hz (setiap 20 ms) ke Serial USB 115200 bps
 * dengan format: timestamp_ms,ax,ay,az,gx,gy,gz
 * (ax,ay,az dalam g; gx,gy,gz dalam deg/s)
 *
 * Library contoh: DFRobot_BMI160 (atau sesuaikan driver BMI160 pilihan Divisi Engineer).
 */

#include <Arduino.h>
#include <Wire.h>
// #include <DFRobot_BMI160.h>  // Aktifkan sesuai library BMI160 yang dipakai Engineer

// Sesuaikan pin I2C ESP32-S3 SuperMini dengan skematik Fritzing Divisi Engineer
constexpr int PIN_I2C_SDA = 8;
constexpr int PIN_I2C_SCL = 9;

constexpr uint32_t SAMPLE_INTERVAL_US = 20000;  // 50 Hz = 20.000 us
uint32_t last_sample_us = 0;

// Faktor konversi standar BMI160 untuk rentang ±8g dan ±500 dps:
// Accel ±8g   -> 4096 LSB/g
// Gyro ±500dps -> 65.6 LSB/(deg/s)
constexpr float ACCEL_LSB_PER_G = 4096.0f;
constexpr float GYRO_LSB_PER_DPS = 65.6f;

// Stub pembacaan sensor — ganti isi fungsi ini dengan driver BMI160 aktual
bool readBMI160(float& ax, float& ay, float& az, float& gx, float& gy, float& gz) {
  // Contoh dengan DFRobot_BMI160:
  // int16_t raw[6];
  // if (bmi160.getAccelGyroData(raw) != 0) return false;
  // gx = raw[0] / GYRO_LSB_PER_DPS;
  // gy = raw[1] / GYRO_LSB_PER_DPS;
  // gz = raw[2] / GYRO_LSB_PER_DPS;
  // ax = raw[3] / ACCEL_LSB_PER_G;
  // ay = raw[4] / ACCEL_LSB_PER_G;
  // az = raw[5] / ACCEL_LSB_PER_G;
  // return true;

  ax = 0.0f; ay = 0.0f; az = 1.0f;
  gx = 0.0f; gy = 0.0f; gz = 0.0f;
  return true;
}

void setup() {
  Serial.begin(115200);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  delay(500);

  // Inisialisasi BMI160 di sini (±8g, ±500 dps, ODR >= 50 Hz)
  Serial.println("timestamp_ms,ax,ay,az,gx,gy,gz");
  last_sample_us = micros();
}

void loop() {
  uint32_t now_us = micros();
  if ((uint32_t)(now_us - last_sample_us) >= SAMPLE_INTERVAL_US) {
    last_sample_us += SAMPLE_INTERVAL_US;

    float ax, ay, az, gx, gy, gz;
    if (readBMI160(ax, ay, az, gx, gy, gz)) {
      Serial.printf("%lu,%.4f,%.4f,%.4f,%.2f,%.2f,%.2f\n",
                    millis(), ax, ay, az, gx, gy, gz);
    }
  }
}
