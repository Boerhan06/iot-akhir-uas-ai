# Panduan Presentasi, Justifikasi Arsitektur, & Q&A Sidang Dosen

**Proyek:** *Smart SOS Gesture Wristband — Sistem Pengenalan Gerakan Permintaan Bantuan Berbasis TinyML, ESP32-S3, dan Firebase IoT*  
**Tim:** Kelompok 2 (PM: Yasir | AI: Burhan, Rasya, Harun | Engineer: Tyas, Kenji, Zulfa, Nelah, Bayu, Diki, Faiz | Fullstack: Alif, Dapin, Bob)

> **Tujuan Dokumen Ini:** Menjadi pegangan tunggal saat presentasi/sidang UAS untuk menjelaskan **mengapa setiap keputusan teknis diambil** (bukan sekadar "ikut-ikutan"), didukung bukti empiris dari **37 referensi ilmiah** ([33 referensi inti](../../docs/MASTER_LITERATUR_PROJECT_IOT_GELANG_SOS.md) + 4 referensi tambahan tervalidasi di `docs/all refrensi/`), serta menyiapkan **22 jawaban kritis atas pertanyaan dan jebakan dosen**.

---

## Daftar Isi

- [Bagian A — Justifikasi Mendalam Setiap Keputusan Teknis](#bagian-a--justifikasi-mendalam-setiap-keputusan-teknis)
  - [1. Pemilihan Hardware & Firmware Zero-Dependency](#1-pemilihan-hardware--firmware-zero-dependency)
  - [2. Pemilihan Gestur SOS: Triple Wrist Twist](#2-pemilihan-gestur-sos-triple-wrist-twist)
  - [3. Signal Processing, 38 Fitur, Magnetometer, & Heartbeat (BPM)](#3-signal-processing-38-fitur-magnetometer--heartbeat-bpm)
  - [4. Pemilihan Model ML: Kenapa Random Forest (3.08 KB), Bukan CNN/LSTM?](#4-pemilihan-model-ml-kenapa-random-forest-308-kb-bukan-cnnlstm)
  - [5. Evaluasi Anti-Leakage, Threshold Optimization, & Parity Test C++](#5-evaluasi-anti-leakage-threshold-optimization--parity-test-c)
  - [6. Arsitektur Database Firebase RTDB & Komunikasi MQTT](#6-arsitektur-database-firebase-rtdb--komunikasi-mqtt)
- [Bagian B — Bank 22 Pertanyaan Kritis & Jebakan Dosen (Academic Defense)](#bagian-b--bank-22-pertanyaan-kritis--jebakan-dosen-academic-defense)
  - [Klaster I — Pertanyaan Jebakan & Integritas Akademik](#klaster-i--pertanyaan-jebakan--integritas-akademik)
  - [Klaster II — Model Machine Learning, Fitur, & Evaluasi](#klaster-ii--model-machine-learning-fitur--evaluasi)
  - [Klaster III — Sensor GY-87, Gestur, & Heartbeat (PPG)](#klaster-iii--sensor-gy-87-gestur--heartbeat-ppg)
  - [Klaster IV — Embedded ESP32-S3, Daya, & Keandalan](#klaster-iv--embedded-esp32-s3-daya--keandalan)
  - [Klaster V — Database Firebase, Keamanan, & Skalabilitas](#klaster-v--database-firebase-keamanan--skalabilitas)
- [Ringkasan Angka Kunci untuk Hafalan Presentasi](#ringkasan-angka-kunci-untuk-hafalan-presentasi)

---

# Bagian A — Justifikasi Mendalam Setiap Keputusan Teknis

## 1. Pemilihan Hardware & Firmware Zero-Dependency

| Komponen | Spesifikasi di Proyek | Alasan Pemilihan & Dasar Ilmiah |
| :--- | :--- | :--- |
| **MCU** | **ESP32-S3 SuperMini** (Dual-core Xtensa LX7 240 MHz, 512 KB SRAM, Wi-Fi/BLE, USB-CDC native) | Bentuk *compact* seukuran ibu jari untuk gelang (*wearable*), memiliki FPU perangkat keras (*hardware floating-point unit*) sehingga kalkulasi 38 fitur `float32` + inferensi Random Forest selesai **< 1–4 ms**. Tervalidasi langsung di literatur sebagai MCU TinyML yang matang (**Gao et al., 2025**; **Mohan et al., 2026**). |
| **IMU Utama** | **GY-87 (MPU6050 6-axis + HMC5883L/QMC5883L 3-axis Magnetometer)** | Modul 10-DOF murah & mudah didapat. Kita menggunakan **MPU6050** (Accelerometer `±8g` + Gyroscope `±500 dps`, DLPF 21 Hz) untuk deteksi gestur dan orientasi `Roll/Pitch`, serta **Magnetometer** (`Heading` & arah mata angin) untuk konteks lokasi/orientasi di dashboard. Kombinasi **MPU6050 + ESP32-S3** juga dipakai langsung pada studi Edge AI **Mohan et al. (2026)**. |
| **Sensor Detak Jantung** | **MAX30102** (I2C `0x57`, *auto-detect*, dengan *fallback* PulseSensor analog) | Memberikan data fisiologis (BPM) untuk menentukan tingkat urgensi (`HIGH` vs `CRITICAL`). |
| **Aktuator Lokal** | **LED + Buzzer** | Gelang didesain ***screenless*** (tanpa layar) demi hemat baterai, tahan banting, dan bisa dioperasikan dalam kondisi panik/gelap. LED + Buzzer memberi umpan balik instan (< 200 ms) bahwa SOS terpicu, bahkan jika Wi-Fi sedang putus. |
| **Firmware C++** | **100% Zero-External-Library** (`Wire.h`, `WiFi.h`, `HTTPClient.h`, `time.h` bawaan ESP32 Core) | Menghilangkan konflik versi library Arduino IDE (seperti `Adafruit_MPU6050`, `I2Cdevlib`, atau `TensorFlow Lite Micro` yang sering gagal kompilasi antar-laptop). Seluruh driver GY-87 ([`gy87_driver.h`](../../firmware_ai/gy87_driver.h)), sensor detak jantung ([`heartbeat_driver.h`](../../firmware_ai/heartbeat_driver.h)), ekstraksi fitur ([`sos_features.h`](../../firmware_ai/sos_features.h)), dan model ML ([`sos_model.h`](../../firmware_ai/sos_model.h)) ditulis langsung dengan register I2C dan C++ standar. |

**Detail Penting di Firmware Real ([`esp32_s3_sos_inference.ino`](../../firmware_ai/esp32_s3_sos_inference.ino)):**
- **Auto-detect Magnetometer:** Banyak modul GY-87 di pasaran memakai chip tiruan QMC5883L (`0x0D`) alih-alih HMC5883L asli (`0x1E`). Driver `gy87_driver.h` otomatis mengaktifkan *I2C Bypass* pada MPU6050 lalu mendeteksi kedua alamat tersebut.
- **Timestamp NTP Asli:** Sinkronisasi waktu via `configTime(7 * 3600, 0, "pool.ntp.org", "time.google.com")` (WIB) menghasilkan Unix epoch milidetik yang valid untuk Firebase.
- **Pembacaan Baterai LiPo Real:** Menggunakan `analogReadMilliVolts()` melalui pembagi tegangan 100k/100k ke kurva tegangan LiPo 3.30V–4.20V (bukan nilai *hardcoded*).
- **Non-blocking Wi-Fi Auto-Reconnect:** Jika Wi-Fi terputus, loop inferensi TinyML 50 Hz dan alarm LED/Buzzer tetap berjalan tanpa *hang*.

---

## 2. Pemilihan Gestur SOS: Triple Wrist Twist

**Definisi Gestur:** Memutar pergelangan tangan bolak-balik (**pronasi–supinasi**, telapak menghadap atas–bawah) sebanyak **3× secara cepat dalam ~1.5–2.0 detik**.

### Matriks Perbandingan 4 Kandidat Gestur

| Kandidat Gestur | Bisa Dilakukan Saat Duduk / Ruang Sempit / Panik? | Risiko *False Alarm* pada ADL | Sinyal Khas di IMU GY-87 | Keputusan |
| :--- | :---: | :---: | :--- | :---: |
| **Triple Wrist Twist** (Pronasi–Supinasi 3×) | **Sangat Mudah** (tidak butuh ruang gerak lengan) | **Sangat Rendah** | Sangat kuat & periodik di **Gyroscope (`gx`/`gy`)** + perubahan **`Roll/Pitch`**, sementara akselerasi linear (`acc_mag`) relatif sedang | **TERPILIH (Utama)** |
| Rapid Triple Shake (Goyang Lengan 3×) | Cukup mudah, tapi mencolok & butuh ruang | Sedang (mirip mengibaskan air / tepuk tangan) | Lonjakan akselerasi (`acc_mag`) tinggi di semua sumbu | **Cadangan (*Fallback*)** |
| Raise Hand & Hold (Angkat Tangan & Tahan) | Sulit jika sedang terjatuh/terjepit | Tinggi (mirip mengambil barang di rak / melambai) | Hanya perubahan gravitasi statis (`az`) | Ditolak |
| Double Tap Wrist (Ketuk Gelang 2×) | Butuh kedua tangan bebas | Tinggi (terbentur meja/pintu) | *Spike* akselerasi sangat singkat (rentan *aliasing* di 50 Hz) | Ditolak |

> **Catatan Kejujuran Akademik:** *Triple Wrist Twist* adalah **keputusan desain orisinal Divisi AI** yang diturunkan secara rasional dari temuan literatur HAR pergelangan tangan (Klaster 3 & 4 — **Casilari et al., 2017**; **Weiss et al., 2019**; **Chatzaki et al., 2016**), di mana gerakan rotasi pergelangan tangan berulang paling kontras dengan aktivitas harian (berjalan, mengetik, makan, melambai).

---

## 3. Signal Processing, 38 Fitur, Magnetometer, & Heartbeat (BPM)

### A. Sampling Rate 50 Hz & Sliding Window 2.0s (Overlap 50%)
- **Kenapa 50 Hz?** Berdasarkan **Teorema Nyquist–Shannon**, frekuensi gerak manusia (HAR & gestur tangan) dominan berada di rentang **0.3–15 Hz** (**Anguita et al., 2013**; **Weiss et al., 2019**). Sampling **50 Hz** (Nyquist = 25 Hz) sudah sangat cukup menangkap dinamika pronasi–supinasi (~1.5–2 Hz) beserta harmoniknya, sekaligus hemat RAM dan baterai dibanding 100–200 Hz.
- **Kenapa Window 2.0 detik (100 sampel)?** Satu rangkaian *Triple Wrist Twist* membutuhkan waktu ~1.5–2.0 detik. Window 2.0 detik memastikan seluruh 3 siklus putaran tertangkap utuh dalam satu jendela.
- **Kenapa Overlap 50% (stride 1.0 detik / 50 sampel)?** Mencegah *boundary-splitting problem* (gestur yang kebetulan dimulai di tengah window tetap tertangkap utuh di window berikutnya) dan memberikan waktu respons inferensi setiap **1.0 detik**.

### B. Kenapa 38 Fitur Statistik Ringan (Bukan Raw Signal atau FFT Berat)?
Setiap window (100 sampel) diringkas menjadi **38 fitur `float32`** ([`src/features.py`](../../src/features.py) & [`firmware_ai/sos_features.h`](../../firmware_ai/sos_features.h)):
- **30 fitur per-sumbu (`ax, ay, az, gx, gy, gz`):** `mean, std, min, max, rms` (6 × 5 = 30).
- **4 fitur komposit magnitudo & korelasi:** `acc_mag_mean`, `acc_mag_std`, `gyro_mag_mean`, `gyro_mag_rms` (terinspirasi fitur SVM `sqrt(ax²+ay²+az²)` dan RMS dari **Mohan et al., 2026** dan **Anguita et al., 2013**).
- **4 fitur orientasi dari GY-87:** `roll_std`, `roll_ptp`, `pitch_std`, `pitch_ptp` — menggunakan rumus trigonometri `atan2` yang identik dengan pembacaan sensor GY-87:
  - $\text{Roll} = \text{atan2}(a_y, a_z) \times \frac{180}{\pi}$
  - $\text{Pitch} = \text{atan2}(-a_x, \sqrt{a_y^2 + a_z^2}) \times \frac{180}{\pi}$
- **Kenapa hanya fitur *time-domain* (`O(N)`)?** Kompleksitas $O(N)$ dengan $N=100$ selesai dalam **< 0.5 ms** di ESP32-S3 tanpa alokasi buffer FFT kompleks. Fitur `std` dan `ptp` (*peak-to-peak*) pada `Roll/Pitch` secara langsung menangkap ayunan sudut pergelangan tangan saat *wrist twist* tanpa bergantung pada sudut awal tangan.

### C. Kenapa Magnetometer (`MX, MY, MZ, Heading`) TIDAK Masuk Fitur ML?
Ini adalah keputusan rekayasa yang sangat penting:
1. **Heading-Invariance:** Jika pengguna melakukan *Triple Wrist Twist* sambil menghadap Utara (`Heading ≈ 0°`) lalu lain waktu menghadap Selatan (`Heading ≈ 180°`), nilai `MX, MY, MZ` berubah drastis padahal gesturnya sama. Memasukkan magnetometer ke fitur ML akan menyebabkan **overfitting terhadap arah mata angin**.
2. **Interferensi Ferromagnetik:** Medan magnet bumi (~25–65 µT) sangat mudah terdistorsi di dalam ruangan oleh besi meja, laptop, motor listrik, atau rangka gedung.
3. **Peran Sebenarnya:** Nilai `heading_deg` dan `compass_dir` (mis. `Timur Laut`) tetap dikirim ke **Firebase RTDB** sebagai **konteks orientasi perangkat** bagi caregiver/dashboard, bukan penentu keputusan SOS.

### D. Kenapa Heartbeat (BPM) Jadi Verifikasi Sekunder (*Rule-Based*), Bukan Fitur ML?
1. **Perbedaan Skala Waktu (*Time-Scale Mismatch*):** Gestur SOS berlangsung **2 detik**, sedangkan respons fisiologis detak jantung (lonjakan adrenalin/stres) memiliki jeda (*physiological lag*) **5–15 detik**.
2. ***Motion Artifact* PPG:** Sensor optik PPG (MAX30102/PulseSensor) sangat rentan terhadap pergeseran kulit dan aliran darah lokal saat pergelangan tangan diputar cepat (**Klaster 5 — Salehizadeh et al., 2016**).
3. **Solusi di Proyek Kita — *Inertial Gating* + *Rule-Based Urgency*:**
   - Di [`heartbeat_driver.h`](../../firmware_ai/heartbeat_driver.h), saat magnitudo akselerometer tinggi (`acc_mag > 1.55g` atau `< 0.50g`), pembacaan BPM otomatis ditandai `bpm_valid = false` agar tidak merusak keputusan.
   - Logika urgensi di [`sos_features.h`](../../firmware_ai/sos_features.h):
     - `SOS = False` → **`NORMAL`**
     - `SOS = True` + (`bpm_valid == True` dan `BPM > 110` atau `BPM < 50`) → **`CRITICAL`**
     - `SOS = True` + (BPM normal `50–110` atau `bpm_valid == False`) → **`HIGH`** *(SOS tetap terkirim, tidak pernah diblokir oleh error sensor BPM!)*

---

## 4. Pemilihan Model ML: Kenapa Random Forest (3.08 KB), Bukan CNN/LSTM?

Kita telah membandingkan **5 algoritma ML klasik** melalui benchmark terukur di [`src/train_benchmark.py`](../../src/train_benchmark.py) dan membandingkannya dengan hasil empiris model Deep Learning (1D-CNN, MLP, LSTM) di literatur terbaru pada ESP32 / ESP32-S3:

### Tabel Perbandingan Empiris: Model Kita vs Deep Learning di Literatur

| Model / Studi | Hardware Target | Ukuran Model (Flash) | RAM | Latensi Inferensi | Performa / Risiko Utama |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Random Forest Tiny (Proyek Ini)** — `5 trees, max_depth=4`, 38 fitur | **ESP32-S3** | **3.08 KB** (C++ murni) | **< 2 KB** | **< 1–4 ms** | **CV F1 = 0.9948**, Recall 98.96%, **FAR = 0.00%** |
| **Ali & Akhtar (2026)** — *TinyML Wearables* (Tree/RF vs DL) | MCU Wearable | < 15 KB | Rendah | < 5 ms | Menyimpulkan model berbasis pohon (*tree-based*) paling efisien daya & memori untuk fitur tabular IMU |
| **Mohan et al. (2026)** — MLP Edge AI (MPU6050 + ESP32-S3) | **ESP32-S3** | 20–30 KB | Sedang | < 100 ms | Akurasi 95% (6–10× lebih besar dari model kita) |
| **Gao et al. (2025)** — Res-CNN-LSTM INT8 | **ESP32-S3** | **73 KB** | **74.2 KB** | **44.9 ms** (119 mA) | Akurasi 88.28% — butuh runtime neural & konsumsi arus puncak 119 mA (~17.7 mJ/inferensi) |
| **Gupta & Shivhare (2025)** — 1D-CNN & CNN-LSTM | ESP32 | **172–268 KB** | **52–84 KB** | **13–26 ms** | **~55× hingga 87× lebih besar** dari Random Forest kita |
| **Okoro et al. (2026)** — Multimodal LSTM Unsupervised | Raspberry Pi 4 (terlalu berat utk MCU) | **196 KB** (INT8) | Tinggi | Tinggi | Recall 98.97%, tetapi **Precision hanya 8.79%** (**3.994 false positives**, FPR 4.57%) — berbahaya untuk sistem SOS! |

**Kesimpulan 4 Alasan Kuat Memilih Random Forest:**
1. **Efisiensi Ekstrem untuk Wearable:** Hanya **3.08 KB** (5 pohon, 41 node) tanpa butuh TensorFlow Lite Micro (yang saja memakan ~60–120 KB Flash overhead).
2. **Tahan Noise & Variasi Non-Linear:** Menggabungkan voting beberapa pohon dangkal (`max_depth=4`) mencegah *overfitting* dibanding *Single Decision Tree* dan menangkap interaksi non-linear antar sumbu Gyroscope + Roll/Pitch lebih baik daripada model linear (SVM/LogReg).
3. **Transparan & Dapat Diaudit (*Explainable AI*):** Kita bisa menampilkan **Feature Importance** secara langsung (`outputs/reports/feature_importance.png`) untuk membuktikan ke dosen bahwa model benar-benar belajar dari fitur rotasi pergelangan tangan (`gx/gy`, `gyro_mag`, `roll_ptp`), bukan *noise* acak.
4. **Zero-Dependency C++ Export:** Pohon keputusan dapat diterjemahkan langsung menjadi rangkaian `if-else` C++ murni (`firmware_ai/sos_model.h`) yang 100% deterministik.

---

## 5. Evaluasi Anti-Leakage, Threshold Optimization, & Parity Test C++

1. **Anti Data Leakage dengan `GroupKFold` per Subjek:**
   - Karena jendela sinyal memiliki *overlap 50%*, jika kita memakai `train_test_split` acak, sebagian sampel dari gerakan yang sama akan bocor ke data latih dan uji (*temporal leakage*), sehingga akurasi terlihat tinggi secara palsu.
   - Dengan **`GroupKFold` berbasis `subject_id`** (mis. latih di S01–S05, uji di S06 yang belum pernah dilihat), kita menguji **generalisasi lintas pengguna (*subject-independent*)**.
2. **Optimasi Threshold via Kurva *Precision-Recall* (`0.60`):**
   - Untuk sistem SOS, *False Alarm* (FPR tinggi) membuat pengguna/caregiver mengalami *alarm fatigue* dan mematikan alat, sedangkan *False Negative* berbahaya bagi keselamatan.
   - Alih-alih memakai threshold default `0.50`, kita mengoptimasi threshold pada probabilitas *out-of-fold* sehingga didapat **threshold optimal `0.60`** dengan **CV F1 = `0.9948`**, **Recall SOS = `98.96%` (95/96)**, dan **False Alarm Rate = `0.00%` (0/894)** di seluruh 8 aktivitas harian (termasuk 3 *hard-negative*: mengetik, melambai, bertepuk tangan).
3. **Verifikasi 1:1 Parity Python vs C++ (`g++`):**
   - Melalui [`src/verify_cpp_parity.py`](../../src/verify_cpp_parity.py), kita mengompilasi langsung `sos_features.h` + `sos_model.h` menggunakan `g++ -O2 -std=c++17` dan mengujinya pada **80 window mentah** (SOS + seluruh ADL).
   - Hasil: **80/80 cocok (100.00%)** dengan **selisih probabilitas maksimum `0.0000000`**. Artinya, perilaku model di ESP32-S3 dijamin identik dengan hasil riset di Python.

---

## 6. Arsitektur Database Firebase RTDB & Komunikasi MQTT

### Kenapa Firebase Realtime Database (RTDB) + MQTT?
- **Firebase Realtime Database** dipilih untuk integrasi *real-time* ke dashboard web/mobile (Divisi Fullstack) karena menggunakan protokol WebSocket persisten dengan latensi push rendah (< 200 ms dari server region `asia-southeast1` Singapura) dan mendukung **REST API HTTPS ringan (`PATCH`/`POST`)** langsung dari `HTTPClient` ESP32-S3 tanpa perlu SDK berat.
- **MQTT** tetap didukung sebagai protokol standar IoT *publish/subscribe* (*broker-decoupled*) apabila nanti ingin dihubungkan ke layanan notifikasi pihak ketiga (Telegram Bot, WhatsApp Gateway, atau Home Assistant).

### Kenapa Struktur Database Dipisah Menjadi 2 Node Utama?

```json
{
  "devices": {
    "wristband-01": {
      "status": "ONLINE",
      "owner_name": "Pengguna Prototipe 1",
      "last_seen_ms": 1795996419344,
      "battery_pct": 88,
      "bpm": 124,
      "bpm_valid": true,
      "roll_deg": 10.51,
      "pitch_deg": 9.68,
      "heading_deg": 23.33,
      "compass_dir": "Timur Laut",
      "sos_active": true,
      "urgency": "CRITICAL",
      "model_version": "rf_v1.0"
    }
  },
  "sos_events": {
    "wristband-01": {
      "-P7dicms6vf5iJDB_D5l": {
        "timestamp_ms": 1795996419344,
        "sos_detected": true,
        "gesture": "triple_wrist_twist",
        "confidence": 1.0,
        "urgency": "CRITICAL",
        "bpm": 124,
        "bpm_valid": true,
        "roll_deg": 10.51,
        "pitch_deg": 9.68,
        "heading_deg": 23.33,
        "compass_dir": "Timur Laut",
        "inference_ms": 19.04,
        "model_version": "rf_v1.0",
        "acknowledged": false
      }
    }
  }
}
```

1. **Node `devices/{deviceId}` (State / Status Terkini — di-`PATCH`):** Menyimpan *snapshot* kondisi terakhir perangkat (online/offline, baterai, BPM, orientasi GY-87, status SOS aktif). Ukurannya konstan (`O(1)`), sehingga dashboard selalu cepat memuat status gelang tanpa mengunduh ribuan riwayat lama.
2. **Node `sos_events/{deviceId}/{pushId}` (Immutable Event Log — di-`POST`):** Menyimpan riwayat setiap kejadian SOS beserta *confidence*, *urgency*, waktu kejadian, dan flag `acknowledged` (apakah caregiver sudah merespons). Dipisah agar jejak audit darurat tidak tertimpa oleh telemetri normal.
3. **Validasi Skema Ketat ([`database.rules.json`](../../database.rules.json)):** Setiap field divalidasi tipe data dan rentangnya di sisi server Firebase (misalnya `battery_pct >= 0 && <= 100`, `confidence >= 0 && <= 1`, `urgency` hanya boleh `NORMAL|HIGH|CRITICAL`, `bpm >= 0 && <= 250`) serta diindeks dengan `.indexOn: ["timestamp_ms", "urgency"]` agar kueri riwayat cepat.

---

# Bagian B — Bank 22 Pertanyaan Kritis & Jebakan Dosen (Academic Defense)

Gunakan jawaban-jawaban ini dengan nada **tenang, jujur secara ilmiah, dan langsung merujuk pada data/kode/literatur**.

---

## Klaster I — Pertanyaan Jebakan & Integritas Akademik

### Q1. "Kok F1-Score kalian 99.48% dan False Alarm 0%? Ini overfitting atau pakai data palsu?"
> **Jawaban Jujur & Defensif:**
> "Betul Pak/Bu, kami transparan sejak awal: angka **99.48% F1 dan 0% FAR** pada tahap pipeline awal ini berasal dari **dataset sintetis berbasis fisika GY-87** (6 subjek, 990 windows, termasuk 3 *hard-negative* ADL) yang sengaja kami buat untuk memvalidasi seluruh pipeline *end-to-end*—mulai dari ekstraksi 38 fitur, `GroupKFold`, export C++, hingga parity test `g++`—sebelum sesi pengumpulan data primer selesai. Pada data real dari manusia nanti, kami sangat menyadari akurasi akan turun (target realistis di literatur wearable HAR adalah **Recall ≥ 90–95%** dan **FAR < 1–3%**). Untuk itu, kami sudah menyiapkan skrip `npm run data:collect` dan firmware `esp32_s3_data_collector.ino` agar begitu data primer 5–10 subjek terkumpul, seluruh model tinggal dilatih ulang dengan satu perintah `npm run ai:all`."

### Q2. "Kalau data primer nanti akurasinya turun drastis (misalnya jadi 80%), apa rencana mitigasi kalian?"
> **Jawaban:**
> "Kami punya 4 lapis mitigasi yang sudah disiapkan di pipeline:
> 1. **Penambahan Hard-Negative ADL:** Merekam aktivitas yang paling sering memicu *false positive* di dunia nyata (misalnya mengeringkan tangan, membuka tutup botol, mengocok minuman) lalu menambahkannya ke kelas `Normal`.
> 2. **Penyesuaian Kapasitas Pohon:** Grid search kami sudah mencakup `n_estimators` hingga 25 dan `max_depth` hingga 7—masih di bawah ~25 KB Flash ESP32-S3.
> 3. **Optimasi Threshold & Debounce:** Menaikkan threshold kurva PR atau mewajibkan 2 window berurutan (*consecutive voting*) jika FAR terlalu tinggi.
> 4. **Fallback Gesture:** Jika uji coba lapangan menunjukkan *Triple Wrist Twist* terlalu bervariasi antar-pengguna, kami sudah menyiapkan gestur cadangan ***Rapid Triple Shake*** tanpa mengubah arsitektur pipeline sedikit pun."

### Q3. "Apakah gerakan *Triple Wrist Twist* ini ada di paper referensi, atau kalian karang sendiri?"
> **Jawaban:**
> "Secara jujur, **nama dan spesifikasi *Triple Wrist Twist* adalah desain orisinal tim kami** yang dirumuskan berdasarkan prinsip dari studi literatur HAR pergelangan tangan (seperti **Weiss et al., 2019** dan **Casilari et al., 2017**). Literatur menunjukkan bahwa deteksi jatuh (*fall detection*) standar tidak mencakup kasus darurat non-jatuh (seperti ancaman kriminal, sesak napas saat duduk, atau terjebak). Oleh karena itu, kami merancang gestur aktif yang bisa dilakukan diam-diam saat duduk/ruang sempit namun menghasilkan profil rotasi Gyroscope yang sangat kontras dari aktivitas harian."

### Q4. "Apa keterbatasan utama (*limitations*) dari sistem kalian saat ini?"
> **Jawaban (Menunjukkan Kematangan Riset):**
> "Ada 4 keterbatasan yang kami dokumentasikan secara terbuka:
> 1. **Ketergantungan Wi-Fi untuk Cloud:** Saat di luar jangkauan Wi-Fi, notifikasi Firebase tertunda (meskipun deteksi TinyML dan alarm LED/Buzzer lokal tetap bekerja 100% offline). Pengembangan lanjutannya bisa menggunakan BLE ke smartphone atau modul NB-IoT/LoRa.
> 2. **Keamanan Firebase Mode Prototipe:** Saat ini `database.rules.json` memvalidasi skema ketat, namun belum memakai Firebase Auth per-perangkat demi kemudahan pengujian integrasi antardivisi.
> 3. **Keterbatasan PPG Saat Bergerak:** Sensor MAX30102 tetap rentan *motion artifact* saat tangan bergerak cepat, sehingga kami memakai *Inertial Gating* agar BPM tidak merusak deteksi SOS.
> 4. **Pengujian Data Primer:** Evaluasi penuh pada subjek manusia yang beragam (usia, tangan kiri/kanan, kekencangan tali gelang) masih menjadi tahap validasi lapangan berikutnya."

---

## Klaster II — Model Machine Learning, Fitur, & Evaluasi

### Q5. "Kenapa tidak pakai Deep Learning (1D-CNN atau LSTM) padahal ESP32-S3 cukup kuat dan punya instruksi vektor (PIE/SIMD)?"
> **Jawaban (Berbasis Bukti Paper 2025–2026):**
> "Secara teknis ESP32-S3 memang bisa menjalankan CNN/LSTM, tetapi untuk **wearable bertenaga baterai** ada biaya besar yang tercatat langsung di literatur terbaru:
> - **Gao et al. (2025)** menguji Res-CNN-LSTM INT8 langsung di **ESP32-S3**: butuh **73 KB Flash, 74.2 KB RAM, 44.9 ms latensi, dan arus puncak 119 mA**.
> - **Gupta & Shivhare (2025)** di ESP32: 1D-CNN butuh **172 KB Flash**, CNN-LSTM **268 KB Flash**.
> - **Okoro et al. (2026)** menunjukkan LSTM unsupervised pada IoT menghasilkan **Precision hanya 8.79% (3.994 false positives)** yang sangat berbahaya bagi sistem SOS.
>
> Bandingkan dengan **Random Forest 5 pohon (`max_depth=4`)** kami: hanya **3.08 KB Flash** (~24–87× lebih kecil), **< 2 KB RAM**, inferensi **< 4 ms**, tanpa runtime TFLite Micro, dan *feature importance*-nya transparan. Selain itu, dengan dataset primer proyek mahasiswa (ratusan hingga ribuan window, bukan jutaan), model *tree-based* pada fitur domain terbukti lebih tahan *overfitting* dibanding Deep Learning."

### Q6. "Kenapa pakai `GroupKFold` dan bukan `KFold` biasa atau `train_test_split` 80:20?"
> **Jawaban:**
> "Karena kami memakai *sliding window* dengan **overlap 50%**. Jika data dipecah secara acak (`KFold` biasa / `train_test_split`), window ke-$t$ dan window ke-$(t+1)$ berbagi 50% sampel sinyal yang persis sama—satu bisa masuk training dan satunya ke testing (*data leakage*). Selain itu, pola gerak tiap orang unik. **`GroupKFold` berbasis `subject_id`** memastikan seluruh data satu orang tidak pernah tercampur antara latih dan uji, sehingga metrik yang kita laporkan benar-benar mencerminkan kemampuan model mengenali **pengguna baru**."

### Q7. "Bagaimana cara kalian menentukan threshold `0.60`? Kenapa bukan default `0.50`?"
> **Jawaban:**
> "Pada masalah klasifikasi tidak seimbang (*imbalanced*: 96 window SOS vs 894 window Normal), threshold default `0.50` sering tidak optimal. Di [`src/train_benchmark.py`](../../src/train_benchmark.py), kami menyapu seluruh kandidat threshold menggunakan **kurva Precision-Recall** pada probabilitas *out-of-fold* untuk memaksimalkan F1-Score sambil menjaga *False Alarm Rate* tetap minimum. Untuk Random Forest 5 pohon (probabilitas diskrit kelipatan 0.2), threshold `0.60` berarti minimal **3 dari 5 pohon** (mayoritas kuat) harus sepakat bahwa gestur tersebut adalah SOS."

### Q8. "Kenapa cuma 5 pohon dan kedalaman 4? Apakah tidak *underfitting*?"
> **Jawaban:**
> "Pemilihan `n_estimators=5, max_depth=4` bukan tebakan, melainkan hasil **Grid Search otomatis** (menguji 5, 10, 15, 25 pohon × depth 3, 4, 5, 7) dengan aturan **TinyML Trade-off**: memilih model paling ringan yang masih berada dalam margin 0.5% dari F1-Score tertinggi (lihat grafik [`tinyml_tradeoff.png`](../../outputs/reports/tinyml_tradeoff.png)). Kami juga memverifikasi lewat **Learning Curve** di notebook untuk memastikan tidak terjadi *underfitting* maupun *overfitting*."

### Q9. "Dari 38 fitur, mana yang paling berpengaruh? Bagaimana membuktikan model tidak asal menebak?"
> **Jawaban:**
> "Berdasarkan grafik [`feature_importance.png`](../../outputs/reports/feature_importance.png), fitur yang mendominasi keputusan model adalah fitur dinamika **Gyroscope** (`gx_std`, `gx_rms`, `gyro_mag_rms`, `gyro_mag_mean`) dan variasi sudut **orientasi** (`roll_ptp`, `roll_std`). Ini 100% selaras secara fisika dengan gestur *Triple Wrist Twist* yang didominasi kecepatan sudut rotasi pergelangan tangan."

---

## Klaster III — Sensor GY-87, Gestur, & Heartbeat (PPG)

### Q10. "Bagaimana kalau gelang dipakai miring, terbalik, atau dipakai di tangan kanan padahal dilatih di tangan kiri?"
> **Jawaban:**
> "Kami mengantisipasinya di dua level:
> 1. **Level Fitur:** Kami menyertakan fitur **invarian terhadap orientasi**, yaitu magnitudo vektor `acc_mag` dan `gyro_mag` ($\sqrt{x^2+y^2+z^2}$), serta **variasi relatif** (`std` dan `ptp` dari `Roll/Pitch`) alih-alih hanya mengandalkan nilai sudut absolutnya. Putaran searah atau berlawanan jarum jam tetap menghasilkan lonjakan `gyro_mag_rms` dan `roll_ptp` yang sama besar.
> 2. **Level Data:** Dalam SOP pengumpulan data ([`docs/ai/03_rancangan_collecting_dataset_dan_spesifikasi_sensor.md`](../../docs/ai/03_rancangan_collecting_dataset_dan_spesifikasi_sensor.md)), subjek merekam data dengan variasi posisi duduk/berdiri dan variasi posisi gelang agar model belajar toleran terhadap pergeseran tali."

### Q11. "Kenapa Magnetometer (`MX, MY, MZ, Heading`) di GY-87 tidak dimasukkan ke fitur Machine Learning?"
> **Jawaban:**
> "Justru kalau dimasukkan, model akan rusak (*overfitting* terhadap arah mata angin). Jika pengguna memutar pergelangan tangan sambil menghadap Utara lalu besoknya menghadap Barat, nilai magnetometer berubah total padahal gesturnya sama. Selain itu, magnetometer di dalam ruangan sangat mudah terganggu besi/elektronik. Maka magnetometer kami keluarkan dari fitur ML agar model **heading-invariant**, tetapi `heading_deg` dan `compass_dir` tetap kami kirim ke Firebase sebagai **konteks orientasi tambahan**."

### Q12. "Bagaimana kalian menangani *motion artifact* pada sensor detak jantung (MAX30102) saat tangan diputar-putar?"
> **Jawaban:**
> "Kami tidak memasukkan BPM ke dalam input ML, melainkan memisahkannya sebagai **verifikasi sekunder (*rule-based*)** dengan mekanisme ***Inertial Gating*** di [`firmware_ai/heartbeat_driver.h`](../../firmware_ai/heartbeat_driver.h). Ketika akselerometer mendeteksi guncangan kuat (`acc_mag > 1.55g` atau `< 0.50g`), pembacaan PPG dianggap tercemar *motion artifact* (`bpm_valid = false`). Jika gestur SOS terdeteksi saat `bpm_valid = false`, alarm **tetap dikirim** dengan status `HIGH` (tidak diblokir), dan baru naik ke `CRITICAL` jika pembacaan BPM valid dan abnormal (`> 110` atau `< 50` BPM)."

### Q13. "Kenapa frekuensi sampling 50 Hz? Kenapa tidak 10 Hz biar lebih hemat atau 200 Hz biar lebih akurat?"
> **Jawaban:**
> "Pada **10 Hz**, frekuensi Nyquist hanya 5 Hz—terlalu rendah untuk menangkap puncak kecepatan sudut *wrist twist* yang cepat dan berisiko *aliasing*. Pada **200 Hz**, ukuran ring buffer 2 detik membengkak 4× lipat (400 sampel), konsumsi I2C dan daya meningkat signifikan tanpa peningkatan akurasi berarti karena energi gerak manusia dominan di bawah 15 Hz (**Anguita et al., 2013**; **Weiss et al., 2019**). **50 Hz** adalah *sweet spot* standar industri wearable HAR."

### Q14. "Bagaimana cara mencegah *spam* notifikasi SOS jika pengguna terus memutar tangannya karena panik?"
> **Jawaban:**
> "Di firmware ([`esp32_s3_sos_inference.ino`](../../firmware_ai/esp32_s3_sos_inference.ino)), kami menerapkan **Cooldown Timer 10 detik** (`SOS_COOLDOWN_MS = 10000`). Setelah satu event SOS dipicu dan dikirim ke Firebase, sistem menahan pengiriman duplikat selama 10 detik sambil tetap menyalakan indikasi LED/Buzzer lokal agar caregiver tidak kebanjiran ratusan notifikasi dalam beberapa detik."

---

## Klaster IV — Embedded ESP32-S3, Daya, & Keandalan

### Q15. "Bagaimana kalian yakin hasil prediksi C++ di ESP32-S3 sama persis dengan Python di laptop?"
> **Jawaban:**
> "Kami tidak hanya berasumsi, kami membuktikannya lewat **Parity Test otomatis** ([`src/verify_cpp_parity.py`](../../src/verify_cpp_parity.py)). Skrip tersebut mengompilasi file header yang persis sama dipakai ESP32 (`sos_features.h` + `sos_model.h`) dengan `g++ -O2 -std=c++17`, lalu mengumpankan 80 window sinyal mentah yang sama ke Python dan C++. Hasilnya **80/80 prediksi identik (100.00%)** dengan selisih probabilitas maksimum **`0.0000000`**. Ini karena kedua sisi memakai tipe data `float32` dan rumus ekstraksi fitur 1:1."

### Q16. "Kenapa tidak pakai TensorFlow Lite for Microcontrollers (TFLM) atau Edge Impulse saja?"
> **Jawaban:**
> "Pertama, TFLM dirancang untuk jaringan saraf (*neural networks*) dan membawa *overhead* Flash 60–120 KB serta dependensi pustaka yang berat; untuk Random Forest 5 pohon, ekspor C++ murni kami hanya **3.08 KB** dan **zero-dependency**. Kedua, dengan membangun pipeline penuh sendiri di Python + C++ (bukan *black-box* Edge Impulse), seluruh proses *preprocessing*, `GroupKFold`, *threshold tuning*, hingga kode C++ dapat kami audit, reproduksi, dan jelaskan baris demi baris."

### Q17. "Kalau Wi-Fi mati atau lemah saat kejadian darurat, apakah gelang jadi macet (*hang*) atau gagal mendeteksi?"
> **Jawaban:**
> "Tidak. Karena inferensi TinyML berjalan **100% lokal (*on-device*) di ESP32-S3**, deteksi gestur dan aktivasi **LED + Buzzer lokal** sama sekali tidak bergantung pada Wi-Fi. Selain itu, fungsi koneksi Wi-Fi di firmware dibuat ***non-blocking*** (mencoba *reconnect* berkala tiap 15 detik dengan timeout HTTP pendek 3.5 detik) agar loop akuisisi sensor 50 Hz tidak pernah terblokir."

### Q18. "Berapa estimasi konsumsi daya & daya tahan baterai gelang ini?"
> **Jawaban:**
> "Pada mode aktif kontinu (ESP32-S3 + Wi-Fi aktif + GY-87 50 Hz + MAX30102), rata-rata arus berkisar **60–100 mA** (dengan lonjakan ~180–240 mA sesaat saat transmisi HTTP Wi-Fi). Dengan baterai LiPo standar wearable **400–500 mAh**, prototipe bertahan sekitar **4–7 jam** operasi kontinu. Untuk optimasi produksi ke depan, Wi-Fi bisa dimatikan saat normal (*Wi-Fi modem sleep* / bangun hanya saat SOS terdeteksi atau telemetri periodik tiap 60 detik), yang dapat menekan arus rata-rata ke ~15–25 mA sehingga baterai bertahan **16–24+ jam**."

---

## Klaster V — Database Firebase, Keamanan, & Skalabilitas

### Q19. "Kenapa pakai Firebase Realtime Database (RTDB), bukan Firestore atau MySQL/PostgreSQL biasa?"
> **Jawaban:**
> "Tiga alasan utama:
> 1. **Latensi Push Real-Time:** RTDB berbasis WebSocket persisten dengan server regional **Singapore (`asia-southeast1`)**, sehingga begitu ESP32 mengirim `POST` SOS, dashboard caregiver langsung berbunyi dalam hitungan sub-detik tanpa perlu *polling*.
> 2. **REST API Super Ringan untuk MCU:** ESP32-S3 cukup mengirim HTTP `PATCH`/`POST` JSON sederhana via `HTTPClient` bawaan tanpa SDK berat.
> 3. **Efisiensi Bandwidth:** Payload JSON kecil (~300 byte) sangat cocok untuk kuota Spark Plan gratis dan hemat energi radio Wi-Fi di gelang."

### Q20. "Kenapa `database.rules.json` masih `.read: true` dan `.write: true`? Bukannya tidak aman kalau orang lain bisa menimpa data SOS?"
> **Jawaban Jujur & Solusi Konkret:**
> "Betul Pak/Bu, itu catatan keamanan yang sangat tepat. Pada tahap prototipe ini, kami sengaja membuka akses tulis sambil memasang **validasi skema ketat (`hasChildren`, tipe data, dan rentang nilai)** di `database.rules.json` agar pengujian paralel antara Divisi AI, Engineer, dan Fullstack berjalan lancar. Untuk tahap *production*, langkah pengamanannya sudah jelas: mengaktifkan **Firebase Authentication** (Custom Token / Email-Password untuk dashboard caregiver, serta **Device Secret / Auth Token** pada query `?auth=<token>` di ESP32-S3) sehingga setiap perangkat hanya boleh menulis ke node `devices/$deviceId` miliknya sendiri (`auth.uid == $deviceId`)."

### Q21. "Kalau nanti ada 100 gelang dipakai bersamaan, apakah struktur database kalian bisa *scale*?"
> **Jawaban:**
> "Bisa, karena struktur JSON kami sudah **ternormalisasi (*flat*) dan dipartisi per `deviceId`**:
> - `devices/{deviceId}` menyimpan status terkini (1 objek kecil per gelang).
> - `sos_events/{deviceId}/{pushId}` menyimpan riwayat kejadian terpisah dan sudah dipasangi indeks `.indexOn: ["timestamp_ms", "urgency"]` di `database.rules.json`.
>
> Dengan pemisahan ini, membaca daftar 100 gelang yang online tidak ikut mengunduh ribuan riwayat SOS lama."

### Q22. "Apa kontribusi spesifik masing-masing divisi dan bagaimana kalian memastikan integrasi tidak bentrok?"
> **Jawaban:**
> "Kami mengunci **Kontrak Integrasi tertulis** sejak Minggu 1 ([`docs/ai/05_kontrak_integrasi_engineer_dan_fullstack.md`](../../docs/ai/05_kontrak_integrasi_engineer_dan_fullstack.md)):
> - **Divisi AI** menyerahkan paket C++ *zero-dependency* (`gy87_driver.h`, `heartbeat_driver.h`, `sos_features.h`, `sos_model.h`) beserta API fungsi tunggal `sos_predict_proba()` dan `sos_compute_urgency()`.
> - **Divisi Engineer** merakit hardware (ESP32-S3 SuperMini, GY-87, MAX30102, LED/Buzzer, baterai LiPo) dan meng-flash firmware di Arduino IDE/PlatformIO.
> - **Divisi Fullstack** langsung membaca struktur JSON `devices/` & `sos_events/` dari Firebase RTDB `smart-sos-wistband` tanpa harus menunggu hardware 100% jadi, karena Divisi AI menyediakan simulator *realtime streaming* (`npm run firebase:stream`)."

---

## Ringkasan Angka Kunci untuk Hafalan Presentasi

| Parameter | Nilai Pasti |
| :--- | :--- |
| **MCU & Sensor** | ESP32-S3 SuperMini + GY-87 (MPU6050 `±8g`, `±500 dps` + HMC5883L/QMC5883L) + MAX30102 |
| **Gestur Utama / Cadangan** | *Triple Wrist Twist* (3× pronasi–supinasi ~1.5–2s) / *Rapid Triple Shake* |
| **Sampling & Window** | **50 Hz**, window **2.0 detik** (100 sampel), stride **1.0 detik** (overlap **50%**) |
| **Jumlah Fitur** | **38 fitur `float32`** (30 sumbu IMU + 4 magnitudo + 4 orientasi `Roll/Pitch`) |
| **Model Terpilih** | **Random Forest** (`n_estimators=5`, `max_depth=4`, 41 node total) |
| **Ukuran C++ (`sos_model.h`)** | **3.08 KB** (murni C++, *zero-dependency*, parity `g++` **100.00% / diff 0.0000000**) |
| **Threshold & Metrik (Sintetis)** | Threshold **`0.60`** · CV F1 **`0.9948`** · Recall **`98.96%`** · FAR **`0.00%`** (`GroupKFold`) |
| **Cooldown & Urgency** | Cooldown **10 detik** · `NORMAL` / `HIGH` / `CRITICAL` (BPM > 110 atau < 50 + *Inertial Gating*) |
| **Database Cloud** | Firebase RTDB (`smart-sos-wistband`, region `asia-southeast1` Singapore), 2 node (`devices/`, `sos_events/`) |
| **Basis Literatur** | **37 referensi ilmiah** (33 inti di 7 klaster + 4 studi baru 2025–2026 di `docs/all refrensi/`) |
