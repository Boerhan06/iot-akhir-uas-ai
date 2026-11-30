<div align="center">

<img src="assets/logo.png" alt="Smart SOS Gesture Wristband Logo" width="140" />

# Smart SOS Gesture Wristband — AI & TinyML

**Sistem Pengenalan Gerakan Permintaan Bantuan Berbasis TinyML, ESP32-S3, dan Firebase IoT**  
*Proyek Akhir UAS IoT × Machine Learning — Kelompok 2 (Divisi AI)*

<p>
  <img src="https://img.shields.io/badge/MCU-ESP32--S3%20SuperMini-E7352C?style=for-the-badge&logo=espressif&logoColor=white" alt="ESP32-S3" />
  <img src="https://img.shields.io/badge/IMU-GY--87%2010--DOF%2050Hz-2563EB?style=for-the-badge" alt="GY-87 (MPU6050 + HMC5883L)" />
  <img src="https://img.shields.io/badge/TinyML-Random%20Forest%207.31KB-16A34A?style=for-the-badge&logo=scikitlearn&logoColor=white" alt="TinyML" />
  <img src="https://img.shields.io/badge/Database-Firebase%20RTDB-FFCA28?style=for-the-badge&logo=firebase&logoColor=black" alt="Firebase" />
  <img src="https://img.shields.io/badge/Export-Zero--Dependency%20C%2B%2B-00599C?style=for-the-badge&logo=cplusplus&logoColor=white" alt="C++" />
  <img src="https://img.shields.io/badge/CLI-npm%20scripts-CB3837?style=for-the-badge&logo=npm&logoColor=white" alt="npm" />
</p>

[Arsitektur](#-arsitektur-sistem) •
[Perintah npm](#-perintah-singkat-npm-run) •
[Notebook & Grafik](#-eksperimen-interaktif-ipynb--galeri-evaluasi) •
[Firebase RTDB](#-integrasi-firebase-realtime-database) •
[Integrasi Tim](#-panduan-integrasi-antardivisi) •
[Dokumen PR Minggu 1](#-dokumentasi-pr-minggu-1-divisi-ai)

</div>

---

## Ringkasan Proyek

**Smart SOS Gesture Wristband** adalah prototipe gelang pintar (*screenless wearable*) yang mampu mengenali gerakan permintaan bantuan (**Triple Wrist Twist** — pronasi–supinasi pergelangan tangan 3× cepat dalam ~1.5–2 detik) secara **lokal di mikrokontroler ESP32-S3 SuperMini** tanpa bergantung pada koneksi internet saat inferensi.

Model **Random Forest** diekspor menjadi file header C++ murni (*zero-dependency*) sehingga dapat langsung di-`#include` pada Arduino IDE / PlatformIO tanpa runtime berat. Sensor **Heartbeat (BPM)** digunakan sebagai **verifikasi sekunder (*rule-based urgency*)** untuk mencegah *motion artifact* PPG saat tangan bergerak, lalu hasilnya diteruskan ke **MQTT / Firebase Realtime Database**.

### Highlight Performa Model Saat Ini

| Metrik Evaluasi | Hasil Terverifikasi | Keterangan |
| :--- | :---: | :--- |
| **Model Terpilih (Tuned)** | `RandomForest_Tiny` | `n_estimators=15`, `max_depth=4`, `GroupKFold` per subjek |
| **Threshold Optimal** | **`0.533`** | Hasil optimasi kurva *Precision-Recall* (bukan tebakan manual) |
| **CV F1-Score / Recall SOS** | **`1.0000` / `100%`** | Diuji pada 6 subjek (990 windows, termasuk 3 *hard-negative* ADL) |
| **False Alarm Rate (FAR)** | **`0.00%`** | Nol salah deteksi pada 8 aktivitas harian (jalan, mengetik, melambai, dll.) |
| **Ukuran TinyML C++ (`sos_model.h`)** | **`7.31 KB`** | 15 pohon, 119 node total, murni C++ tanpa library ML tambahan |
| **Parity Python vs C++ (`g++`)** | **`100.00%` (80/80)** | Selisih probabilitas maksimum `0.0000000` |

---

## Arsitektur Sistem

```mermaid
flowchart LR
    A["GY-87 (MPU6050 + HMC5883L)\n50 Hz (±8g, ±500 dps)"] --> B["Ring Buffer ESP32-S3\nWindow 2.0s (100 sampel)\nOverlap 50%"]
    B --> C["sos_features.h\n38 Fitur Statistik Ringan"]
    C --> D["sos_model.h\nTinyML Random Forest\n(7.31 KB Pure C++)"]
    D --> E{"P(SOS) >= 0.533\n& Cooldown 10s?"}
    E -- "Tidak" --> F["Status: NORMAL"]
    E -- "Ya" --> G["Aktifkan LED + Buzzer Lokal"]
    G --> H["Sensor Heartbeat (BPM)\nRule-Based Urgency"]
    H --> I["MQTT / Firebase RTDB\n(smart-sos-wistband)"]
    I --> J["Dashboard Monitoring\n& Notifikasi Caregiver"]
```

---

## Perintah Singkat (`npm run`)

Seluruh perintah panjang Python, Jupyter Notebook, Firebase CLI, dan GitHub sudah dibungkus rapi melalui **`package.json`** + **`scripts/run.mjs`** (Node.js) dan otomatis mengatur `OPENBLAS_NUM_THREADS=1` agar stabil di Windows.

### Setup Awal (Cukup Sekali)
```powershell
npm run setup
```
*(Membuat virtual environment `.venv` dengan `uv` dan memasang seluruh paket dari `requirements.txt`.)*

### Daftar Lengkap Perintah `npm`

| Perintah | Fungsi |
| :--- | :--- |
| `npm run data:synth` | Membuat dataset sintetis GY-87 (MPU6050 + HMC5883L) realistis (6 subjek, 1 SOS + 8 ADL) di `data/raw/` |
| `npm run data:preprocess` | Cleaning data, *sliding window* (2s, overlap 50%), & ekstraksi 38 fitur → `data/processed/features.csv` |
| `npm run ai:train` | Benchmark 5 model (`GroupKFold`), hyperparameter tuning, optimasi threshold, & simpan 6 grafik PNG |
| `npm run ai:export` | Konversi model `.joblib` → C++ header zero-dependency `firmware_ai/sos_model.h` |
| `npm run ai:verify` | Uji parity 1:1 antara Python (`scikit-learn`) dan C++ (`g++`) pada 80 window mentah |
| **`npm run ai:all`** | **Jalankan seluruh pipeline AI sekaligus** (`preprocess` → `train` → `export` → `verify`) |
| `npm run notebook:run` | Eksekusi ulang `notebooks/01_sos_tinyml_experiment.ipynb` & render seluruh 9 grafik *inline* |
| `npm run firebase:test` | Simulasi inferensi gestur SOS (`bpm=124`) → kirim `CRITICAL` ke Firebase RTDB & baca balik |
| `npm run firebase:normal` | Simulasi aktivitas normal (`adl_walking`, `bpm=78`) → update status `NORMAL` di Firebase RTDB |
| `npm run firebase:read` | Membaca status perangkat terkini & 3 riwayat event SOS terakhir dari Firebase RTDB |
| `npm run firebase:stream` | **Streaming simulasi realtime** (kirim update tiap 2 detik + event SOS berkala ke Firebase RTDB) |
| `npm run firebase:deploy` | Deploy aturan validasi `database.rules.json` ke project `smart-sos-wistband` |
| `npm run git:push` | Buat repo GitHub / commit & push perubahan menggunakan `scripts/push_to_github.ps1` |

### Merekam Data Primer dari Gelang ESP32-S3 (Minggu 2–3)
Gunakan `--` untuk meneruskan argumen ke `collect_serial.py`:
```powershell
# Rekam 10 klip SOS (masing-masing 2.5 detik per tekan Enter)
npm run data:collect -- --port COM5 --subject S01 --activity sos_wrist_twist --mode clip --clips 10 --duration 2.5

# Rekam aktivitas normal (ADL) kontinu 30 detik
npm run data:collect -- --port COM5 --subject S01 --activity adl_walking --mode continuous --duration 30
```
Setelah data real terkumpul, hapus file `data/raw/synth_*.csv`, lalu cukup jalankan **`npm run ai:all`** untuk memperbarui model dan `firmware_ai/sos_model.h`.

---

## Eksperimen Interaktif (`.ipynb`) & Galeri Evaluasi

Seluruh eksplorasi data dan evaluasi model tersedia secara interaktif di **[`notebooks/01_sos_tinyml_experiment.ipynb`](notebooks/01_sos_tinyml_experiment.ipynb)**. Notebook ini memanggil langsung modul di `src/` sehingga tidak ada duplikasi kode dan 100% sinkron dengan `firmware_ai/sos_model.h`.

### 8 Tahap di Dalam Notebook (9 Grafik *Inline*)
1. **Sinyal 6-Axis GY-87 (MPU6050 + HMC5883L):** Plot `ax, ay, az` & `gx, gy, gz` membandingkan `sos_wrist_twist` vs 3 *hard-negative* ADL (`adl_writing`, `adl_waving`, `adl_clapping`).
2. **Distribusi Fitur & PCA 2D:** Histogram 4 fitur kunci + peta *scatter plot* PCA 2D klaster SOS vs 8 ADL.
3. **Benchmark 5 Model ML Klasik:** Tabel metrik `GroupKFold`, Grouped Bar Chart, serta **ROC Curve (AUC)** & **Precision-Recall Curve (AP)**.
4. **Hyperparameter Tuning & TinyML Trade-off:** Kurva F1-Score vs estimasi ukuran Flash ESP32-S3 (KB) + **Kurva Optimasi Threshold**.
5. **Learning Curve:** Diagnostik *overfitting/underfitting* terhadap jumlah data training.
6. **Evaluasi Detail:** **Dual Confusion Matrix** (jumlah & %), **Recall SOS vs False Alarm per ADL**, dan **Top-15 Feature Importance**.
7. **Export TinyML & Parity Test:** Export `firmware_ai/sos_model.h` + uji kecocokan C++ via `g++`.
8. **Simulasi Heartbeat (BPM) & Payload MQTT:** Pengujian logika urgency `NORMAL` / `HIGH` / `CRITICAL`.

### Galeri Hasil Evaluasi (`outputs/reports/`)

<table>
  <tr>
    <td width="50%">
      <img src="outputs/reports/confusion_matrix.png" alt="Confusion Matrix" />
      <p align="center"><b>Dual Confusion Matrix (Count & %)</b></p>
    </td>
    <td width="50%">
      <img src="outputs/reports/roc_pr_curves.png" alt="ROC & PR Curves" />
      <p align="center"><b>ROC Curve (AUC) & Precision-Recall Curve</b></p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="outputs/reports/tinyml_tradeoff.png" alt="TinyML Trade-off" />
      <p align="center"><b>TinyML Trade-off: F1-Score vs Ukuran Flash (KB)</b></p>
    </td>
    <td width="50%">
      <img src="outputs/reports/feature_importance.png" alt="Top-15 Feature Importance" />
      <p align="center"><b>Top-15 Fitur Paling Berpengaruh</b></p>
    </td>
  </tr>
</table>

---

## Integrasi Firebase Realtime Database

Project Firebase aktif sudah disiapkan dan tervalidasi skema melalui [`database.rules.json`](database.rules.json):

- **Project ID:** `smart-sos-wistband` (Spark Plan)
- **Region:** `asia-southeast1` (Singapore)
- **Database URL:** `https://smart-sos-wistband-default-rtdb.asia-southeast1.firebasedatabase.app`

### Struktur JSON Tervalidasi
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
        "inference_ms": 19.04,
        "model_version": "rf_v1.0",
        "acknowledged": false
      }
    }
  }
}
```
Jalankan `npm run firebase:test` untuk langsung mengirim hasil inferensi TinyML ke Firebase, dan `npm run firebase:read` untuk membaca balik datanya.

---

## Panduan Integrasi Antardivisi

- **Divisi Engineer (Tyas, Kenji, dkk.):**
  - Salin [`firmware_ai/sos_features.h`](firmware_ai/sos_features.h) dan [`firmware_ai/sos_model.h`](firmware_ai/sos_model.h) ke folder project Arduino IDE / PlatformIO (zero-dependency, cukup `<math.h>`).
  - Gunakan [`firmware_ai/esp32_s3_data_collector.ino`](firmware_ai/esp32_s3_data_collector.ino) untuk sesi rekam data 50 Hz, dan [`firmware_ai/esp32_s3_sos_inference.ino`](firmware_ai/esp32_s3_sos_inference.ino) sebagai referensi integrasi inferensi TinyML.
- **Divisi Fullstack (Alif, Dapin, Bob):**
  - Spesifikasi topik MQTT (`smart-sos/device/<id>/alert` & `/telemetry`), struktur payload JSON, serta node Firebase RTDB (`devices/` & `sos_events/`) terdokumentasi di [`docs/ai/05_kontrak_integrasi_engineer_dan_fullstack.md`](docs/ai/05_kontrak_integrasi_engineer_dan_fullstack.md).

---

## Dokumentasi PR Minggu 1 (Divisi AI)

| No | Dokumen | Isi Ringkas |
| :-: | :--- | :--- |
| 1 | [01 — Studi Literatur & Dataset Eksternal](docs/ai/01_studi_literatur_dan_dataset_eksternal.md) | Sintesis 7 klaster referensi ilmiah diselaraskan ke ESP32-S3 + GY-87 (MPU6050 + HMC5883L) & 5 dataset rujukan (WISDM, UCI HAR, SisFall, MobiAct, Opportunity) |
| 2 | [02 — Kandidat Gesture SOS & Keputusan](docs/ai/02_kandidat_gesture_sos_dan_keputusan.md) | Matriks perbandingan 4 kandidat gesture SOS & alasan mengunci **Triple Wrist Twist** |
| 3 | [03 — Rancangan Collecting & Spesifikasi Sensor](docs/ai/03_rancangan_collecting_dataset_dan_spesifikasi_sensor.md) | Setting GY-87 (MPU6050 + HMC5883L) (`50 Hz`, `±8g`, `±500 dps`), kuota per subjek, SOP lapangan, & pembagian tugas AI |
| 4 | [04 — Arsitektur TinyML & Metode Evaluasi](docs/ai/04_arsitektur_tinyml_dan_evaluasi_model.md) | Formula 38 fitur ringan, kandidat ML klasik, *rule-based urgency* BPM, & evaluasi `GroupKFold` |
| 5 | [05 — Kontrak Integrasi Engineer & Fullstack](docs/ai/05_kontrak_integrasi_engineer_dan_fullstack.md) | Kontrak format Serial CSV, API C++ `sos_predict_proba()`, dan payload JSON MQTT/Firebase |
| 6 | [06 — Sintesis Seluruh Literatur & Kesimpulan Pilihan Teknis](docs/ai/06_sintesis_literatur_dan_kesimpulan_pilihan_teknis.md) | Rangkuman 7 klaster (33 referensi) → justifikasi ilmiah pemilihan model Random Forest, 38 fitur, library, & Firebase |

---

## Struktur Direktori

```text
iot-last/
├── assets/
│   └── logo.png                                    # Logo utama bersudut melengkung
├── docs/
│   ├── MASTER_LITERATUR_PROJECT_IOT_GELANG_SOS.md  # Master 7 klaster literatur
│   └── ai/                                         # 6 dokumen deliverable & sintesis literatur Divisi AI
├── notebooks/
│   └── 01_sos_tinyml_experiment.ipynb              # Notebook eksperimen interaktif (9 grafik inline)
├── scripts/
│   ├── run.mjs                                     # Node.js runner untuk seluruh perintah `npm run`
│   └── push_to_github.ps1                          # Otomatisasi buat repo & push ke GitHub
├── src/
│   ├── config.py                                   # Konfigurasi tunggal (50Hz, window, 38 fitur, BPM rules)
│   ├── features.py                                 # Ekstraksi 38 fitur IMU (1:1 parity dengan C++)
│   ├── collect_serial.py                           # Serial CSV data collector untuk ESP32-S3
│   ├── generate_synthetic_data.py                  # Generator dataset sintetis GY-87 (MPU6050 + HMC5883L) + hard-negative
│   ├── preprocess.py                               # Cleaning, sliding window, & ekstraksi features.csv
│   ├── train_benchmark.py                          # Benchmark, tuning, threshold optimization, & 6 grafik
│   ├── export_tinyml.py                            # Konversi Random Forest -> firmware_ai/sos_model.h
│   ├── verify_cpp_parity.py                        # Verifikasi parity 1:1 Python vs C++ (g++)
│   └── firebase_bridge.py                          # Bridge & tester kirim/baca data ke Firebase RTDB
├── firmware_ai/
│   ├── sos_features.h                              # Ekstraksi 38 fitur C++ zero-dependency
│   ├── sos_model.h                                 # Model Random Forest terkompilasi (7.31 KB)
│   ├── esp32_s3_data_collector.ino                 # Contoh firmware collecting 50 Hz
│   └── esp32_s3_sos_inference.ino                  # Contoh firmware inferensi TinyML + BPM + MQTT
├── outputs/
│   ├── models/                                     # random_forest_tiny.joblib + training_metadata.json
│   └── reports/                                    # CSV, JSON, & 6 grafik evaluasi PNG
├── package.json                                    # Daftar perintah singkat `npm run`
├── requirements.txt                                # Dependensi Python
├── firebase.json & .firebaserc                     # Konfigurasi Firebase CLI (`smart-sos-wistband`)
└── database.rules.json                             # Rules validasi skema Firebase RTDB
```

---

## Tim Proyek (Kelompok 2)

- **Project Manager (PM):** Yasir
- **Divisi AI:** Burhan *(Koordinator)*, Rasya, Harun
- **Divisi Engineer:** Tyas & Kenji *(Koordinator)*, Zulfa, Nelah, Bayu, Diki, Faiz
- **Divisi Fullstack:** Alif *(Koordinator)*, Dapin, Bob
