# 05. Kontrak Integrasi Antardivisi (Engineer & Fullstack)

> **Proyek:** Smart SOS Gesture Wristband  
> **Disusun oleh:** Divisi AI (Burhan, Rasya, Harun)  
> **Tujuan:** Menjadi kesepakatan teknis (*interface contract*) agar Divisi Engineer, Fullstack, dan AI dapat bekerja paralel tanpa konflik format data.

---

## 1. Kontrak AI ↔ Divisi Engineer (Tyas, Kenji, dkk.)

### 1.1 Fase Collecting Dataset (Minggu 2)
Engineer menyediakan firmware sementara pada **ESP32-S3 SuperMini + GY-87 (MPU6050 + HMC5883L)** (contoh siap pakai tersedia di [`firmware_ai/esp32_s3_data_collector.ino`](../../firmware_ai/esp32_s3_data_collector.ino)) dengan ketentuan:
- **Sampling Rate:** 50 Hz (tepat setiap 20 ms menggunakan `micros()`).
- **Rentang Sensor:** Accelerometer `±8g`, Gyroscope `±500 dps`.
- **Output Serial USB (115200 bps):**
  ```text
  timestamp_ms,ax,ay,az,gx,gy,gz
  1020,0.0142,-0.0310,0.9912,0.85,-0.42,0.19
  ```
  - `ax, ay, az` dalam satuan **$g$** (contoh: diam datar → `0, 0, 1.0`).
  - `gx, gy, gz` dalam satuan **°/s (dps)** (contoh: diam → `0, 0, 0`).

### 1.2 Fase Integrasi TinyML di Firmware Utama (Minggu 3)
Divisi AI akan menyerahkan 2 file header C++ **zero-dependency** (tidak perlu install library TFLite atau ML eksternal di Arduino IDE / PlatformIO):
1. `firmware_ai/sos_features.h` — menghitung 38 fitur dari buffer 100 sampel GY-87 (MPU6050 + HMC5883L).
2. `firmware_ai/sos_model.h` — model Random Forest terkompilasi ke fungsi C++ murni.

**Cara panggil di firmware ESP32-S3 (hanya 4 baris kode):**
```cpp
#include "sos_features.h"
#include "sos_model.h"

// 1. Kumpulkan 100 sampel (2 detik @ 50 Hz) ke array ax[100]..gz[100]
// 2. Ekstrak 38 fitur
float features[SOS_NUM_FEATURES];
sos_extract_features(ax, ay, az, gx, gy, gz, SOS_WINDOW_SIZE, features);

// 3. Jalankan inferensi TinyML
float sos_prob = sos_predict_proba(features);
bool is_sos = (sos_prob >= SOS_PROB_THRESHOLD); // default 0.65f
```
Contoh lengkap integrasi dengan ring buffer, cooldown, LED/buzzer, dan BPM tersedia di [`firmware_ai/esp32_s3_sos_inference.ino`](../../firmware_ai/esp32_s3_sos_inference.ino).

---

## 2. Kontrak AI ↔ Divisi Fullstack (Alif, Dapin, Bob)

Divisi AI mengusulkan struktur payload JSON MQTT agar informasi hasil prediksi TinyML dan konteks Heartbeat (BPM) mudah ditampilkan di Dashboard dan dikirim ke Notifikasi (Telegram/WhatsApp).

### 2.1 Usulan Topik MQTT
- **Telemetri berkala (heartbeat/status perangkat, tiap 5–10 detik):**  
  `smart-sos/device/<device_id>/telemetry`
- **Event Darurat SOS (dikirim seketika saat SOS terdeteksi):**  
  `smart-sos/device/<device_id>/alert`

### 2.2 Usulan Format Payload JSON (`alert` & `telemetry`)

```json
{
  "device_id": "wristband-01",
  "timestamp_ms": 1732000123456,
  "sos_detected": true,
  "gesture": "triple_wrist_twist",
  "confidence": 0.92,
  "urgency": "CRITICAL",
  "bpm": 124,
  "bpm_valid": true,
  "battery_pct": 87,
  "inference_ms": 1.4,
  "model_version": "rf_v1.0"
}
```

### 2.3 Definisi Field untuk Dashboard & Notifikasi
| Field | Tipe | Nilai / Makna | Kegunaan di Dashboard / Notifikasi |
| :--- | :--- | :--- | :--- |
| `sos_detected` | `boolean` | `true` / `false` | Memicu status alert merah & kirim notifikasi Telegram/WA. |
| `gesture` | `string` | `"triple_wrist_twist"` atau `"none"` | Informasi jenis gestur yang memicu alarm. |
| `confidence` | `float` | `0.00` – `1.00` | Tingkat keyakinan model TinyML (berguna untuk log & evaluasi). |
| `urgency` | `string` | `"NORMAL"`, `"HIGH"`, `"CRITICAL"` | `"CRITICAL"` jika SOS + BPM abnormal (`>110` atau `<50` BPM dan `bpm_valid=true`). |
| `bpm` | `integer` | `0` – `220` | Ditampilkan pada kartu monitoring detak jantung. |
| `bpm_valid` | `boolean` | `true` / `false` | Menandai apakah pembacaan PPG bebas *motion artifact* (jari/kulit terbaca stabil). |
| `inference_ms` | `float` | mis. `1.4` | Metrik performa TinyML *on-device* untuk dokumentasi UAS. |
| `model_version` | `string` | mis. `"rf_v1.0"` | Melacak versi model yang terpasang pada gelang. |
