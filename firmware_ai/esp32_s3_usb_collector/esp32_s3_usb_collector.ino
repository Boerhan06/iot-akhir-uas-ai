/*
 * Smart SOS Gesture Wristband — Firmware Data Collector GY-87 (Zero External Library)
 * Board  : ESP32-S3 SuperMini (Arduino IDE: Tools -> USB CDC On Boot: Enabled)
 * Sensor : GY-87 (MPU6050 ±8g / ±500 dps + auto-detect HMC5883L/QMC5883L)
 *
 * Mencetak data 14 kolom tepat 50 Hz (setiap 20 ms) ke Serial USB 115200 bps:
 *   timestamp_ms,ax,ay,az,acc_mag,gx,gy,gz,roll,pitch,mx,my,mz,heading
 * Lalu rekam di laptop memakai:
 *   npm run data:collect -- --port COM5 --subject S01 --activity sos_wrist_twist --mode clip --clips 10 --duration 2.5
 */

#include <Arduino.h>
#include "gy87_driver.h"

// Sesuaikan pin I2C ESP32-S3 SuperMini dengan wiring Divisi Engineer
constexpr int PIN_I2C_SDA = 8;
constexpr int PIN_I2C_SCL = 9;
constexpr uint32_t SAMPLE_INTERVAL_US = 20000;  // 50 Hz = 20 ms

GY87Driver gy87;
uint32_t last_sample_us = 0;

void setup() {
  Serial.begin(115200);
  delay(1000);

  if (!gy87.begin(PIN_I2C_SDA, PIN_I2C_SCL)) {
    Serial.println("# ERROR: MPU6050 pada GY-87 tidak terdeteksi! Cek kabel SDA/SCL & 3.3V.");
    while (true) {
      delay(1000);
    }
  }
  Serial.printf("# GY-87 OK | Magnetometer: %s\n", gy87.magnetometerName());
  Serial.println("timestamp_ms,ax,ay,az,acc_mag,gx,gy,gz,roll,pitch,mx,my,mz,heading");
  last_sample_us = micros();
}

void loop() {
  uint32_t now_us = micros();
  if ((uint32_t)(now_us - last_sample_us) >= SAMPLE_INTERVAL_US) {
    last_sample_us += SAMPLE_INTERVAL_US;

    GY87Sample s;
    if (gy87.read(s)) {
      Serial.printf(
          "%lu,%.3f,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f,%.2f\n",
          millis(),
          s.ax, s.ay, s.az, s.acc_mag,
          s.gx, s.gy, s.gz,
          s.roll, s.pitch,
          s.mx, s.my, s.mz, s.heading
      );
    }
  }
}
