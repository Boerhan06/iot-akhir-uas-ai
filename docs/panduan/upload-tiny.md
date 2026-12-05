# Panduan Upload Model TinyML (`sos_model.h`) ke ESP32-S3 SuperMini

Panduan ini menjelaskan langkah lengkap meng-upload model TinyML terbaru (**Iterasi 2**: `RandomForest_Tiny`, `10` pohon, `330` node, **`21.62 KB`**, `threshold = 0.523`) ke papan **ESP32-S3 SuperMini**.

> **Prinsip Penting:** File [`firmware_ai/sos_model.h`](../../firmware_ai/sos_model.h) **tidak di-upload sendirian**. File tersebut adalah *header C++* yang di-`#include` dan di-compile menyatu di dalam firmware [`esp32_s3_sos_inference.ino`](../../firmware_ai/esp32_s3_sos_inference.ino).

---

## 1. Prasyarat Sebelum Upload

1. **Core Resmi Espressif `esp32:esp32` Terpasang** (bukan `arduino:esp32` Nano ESP32). Jika belum, lihat [`instalisasi.md`](instalisasi.md).
2. **Parity C++ Sudah Terverifikasi (`100.00%`):**
   ```powershell
   npm run ai:verify
   ```
3. **Kabel USB-C Data** terhubung langsung ke port USB laptop (pastikan bukan kabel *charge-only*).
4. **Port `COM` Tidak Sedang Dipakai:** Jika **SOS Data Studio** sedang berjalan dan terhubung lewat `Kabel USB`, klik **Putuskan** atau tutup terminal Studio dulu agar `COM3` bebas.

---

## 2. Siapkan Folder Sketch (Wajib 5 File dalam 1 Folder)

Arduino IDE mewajibkan file `.ino` berada di dalam folder bernama sama. Jalankan perintah ini di PowerShell pada root proyek untuk menyalin kelima file terbaru:

```powershell
New-Item -ItemType Directory -Force -Path "firmware_ai\esp32_s3_sos_inference" | Out-Null
Copy-Item `
  "firmware_ai\esp32_s3_sos_inference.ino", `
  "firmware_ai\gy87_driver.h", `
  "firmware_ai\heartbeat_driver.h", `
  "firmware_ai\sos_features.h", `
  "firmware_ai\sos_model.h" `
  -Destination "firmware_ai\esp32_s3_sos_inference\" -Force
```

*(Catatan untuk Divisi Engineer: jika memakai sketch buatan sendiri, cukup salin 4 file `.h` di atas ke folder sketch kalian lalu `#include "sos_features.h"` dan `#include "sos_model.h"`).*

---

## 3. Atur Wi-Fi & Pin Hardware di `.ino`

Buka [`firmware_ai/esp32_s3_sos_inference/esp32_s3_sos_inference.ino`](../../firmware_ai/esp32_s3_sos_inference.ino) lalu sesuaikan bagian konfigurasi atas:

```cpp
// Isi Wi-Fi / Hotspot HP yang ada koneksi internet untuk Firebase RTDB
constexpr const char* WIFI_SSID   = "NAMA_WIFI_KAMU";
constexpr const char* WIFI_PASS   = "PASSWORD_WIFI_KAMU";

// Cek pin ESP32-S3 SuperMini sesuai rangkaian fisik
constexpr int PIN_I2C_SDA       = 8;
constexpr int PIN_I2C_SCL       = 9;
constexpr int PIN_LED_SOS       = 2;
constexpr int PIN_BUZZER        = 3;
constexpr int PIN_PULSE_ANALOG  = -1;  // -1 jika pakai MAX30102 I2C
constexpr int PIN_BATTERY_ADC   = -1;  // -1 jika pembagi tegangan LiPo belum dipasang
```

---

## 4. Proses Compile & Upload ke ESP32-S3

### Cara A — Menggunakan Arduino IDE 2 (GUI)
1. Buka file `firmware_ai/esp32_s3_sos_inference/esp32_s3_sos_inference.ino`.
2. Atur menu **Tools**:
   - **Board:** `ESP32S3 Dev Module`
   - **USB CDC On Boot:** **`Enabled`** *(wajib agar log tampil di Serial Monitor)*
   - **Port:** pilih port ESP32-S3 (misal `COM3`)
3. Klik tombol **Upload** (`Ctrl+U`) dan tunggu hingga muncul `Hard resetting via RTS pin...`.

### Cara B — Menggunakan Terminal PowerShell (`arduino-cli`)
```powershell
$cli = "$env:LOCALAPPDATA\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"
$sketch = "d:\Projek\2026\iot-last\firmware_ai\esp32_s3_sos_inference"

& $cli compile --fqbn "esp32:esp32:esp32s3:CDCOnBoot=cdc" $sketch
& $cli upload -p COM3 --fqbn "esp32:esp32:esp32s3:CDCOnBoot=cdc" $sketch
```

---

## 5. Verifikasi Setelah Upload Berhasil

1. Buka **Serial Monitor** di Arduino IDE pada baud rate **`115200`**.
2. Pastikan muncul inisialisasi sensor **GY-87 (`MPU6050 OK`)**, koneksi Wi-Fi, dan hasil inferensi tiap `1 detik` (`P(SOS)`).
3. Lakukan gerakan **Triple Wrist Twist** 3× cepat pada gelang → cek apakah **LED + Buzzer** menyala dan data event terkirim ke Firebase RTDB (`npm run firebase:read`).

---

## 6. Troubleshooting Cepat

| Masalah | Penyebab | Solusi |
| :--- | :--- | :--- |
| **`Access is denied` / Port sibuk** | `COM3` masih dipegang Serial Monitor / SOS Studio | Tutup Serial Monitor atau klik **Putuskan** di SOS Studio |
| **`Failed to connect to ESP32-S3`** | Board belum masuk mode bootloader | Tahan tombol **`BOOT`**, tekan & lepas **`RST`**, lepas **`BOOT`**, lalu ulangi Upload |
| **Serial Monitor kosong** | `USB CDC On Boot` masih `Disabled` | Ubah `Tools -> USB CDC On Boot` ke **`Enabled`**, lalu upload ulang |
| **Ingin rekam data mentah lagi** | Firmware inferensi mengganti firmware collector | Upload ulang [`esp32_s3_usb_collector.ino`](../../firmware_ai/esp32_s3_usb_collector/esp32_s3_usb_collector.ino) |
