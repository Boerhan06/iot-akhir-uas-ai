# Smart SOS Gesture Wristband — Divisi AI (TinyML)

**Proyek Akhir IoT × Machine Learning — Kelompok 2**  
**Divisi AI:** Burhan (Koordinator), Rasya, Harun  
**Target Hardware:** ESP32-S3 SuperMini + BMI160 (6-axis IMU) + Sensor Heartbeat (PPG) + LED & Buzzer + MQTT

Repositori ini berisi seluruh deliverable **PR Minggu 1**, pipeline **Machine Learning & TinyML (Python)**, alat **Serial CSV Data Collector**, serta file **C++ Header Zero-Dependency** (`sos_features.h` & `sos_model.h`) yang siap diintegrasikan oleh Divisi Engineer ke firmware **ESP32-S3 SuperMini**.

---

## Ringkasan Keputusan Teknis Divisi AI

| Aspek | Keputusan Terkunci |
| :--- | :--- |
| **Gesture SOS Utama** | **Triple Wrist Twist** (pronasi–supinasi pergelangan tangan 3× cepat dalam ~1.5–2 detik). Cadangan: *Rapid Triple Shake*. |
| **Skema Klasifikasi** | Biner: `SOS (1)` vs `Normal (0)` dengan metadata 8 sub-aktivitas ADL untuk analisis *False Alarm Rate (FAR)*. |
| **Sensor Input TinyML** | **BMI160 6-axis IMU** (`ax, ay, az` dalam $g$ [±8g]; `gx, gy, gz` dalam °/s [±500 dps]) @ **50 Hz**. |
| **Peran Heartbeat (BPM)** | **Rule-based secondary verification** pasca-deteksi gestur untuk menentukan tingkat urgensi (`NORMAL`, `HIGH`, `CRITICAL`) pada payload MQTT — menghindari *motion artifact* PPG saat tangan berputar. |
| **Sliding Window & Fitur** | Window **2.0 detik (100 sampel)**, overlap **50% (stride 1.0 detik)** → **34 fitur statistik ringan** (identik 1:1 antara Python dan C++). |
| **Model & Export TinyML** | Benchmark ML klasik (*Random Forest, Decision Tree, Extra Trees, Linear SVM, Logistic Regression*) via **GroupKFold per subjek**. Model utama **Random Forest** diekspor ke C++ header murni (`sos_model.h`, zero-dependency). |

---

## Struktur Direktori

```text
iot-last/
├── README.md
├── requirements.txt
├── docs/
│   ├── MASTER_LITERATUR_PROJECT_IOT_GELANG_SOS.md      # Kumpulan 7 klaster referensi ilmiah
│   └── ai/                                             # Deliverable PR Minggu 1 Divisi AI
│       ├── 01_studi_literatur_dan_dataset_eksternal.md
│       ├── 02_kandidat_gesture_sos_dan_keputusan.md
│       ├── 03_rancangan_collecting_dataset_dan_spesifikasi_sensor.md
│       ├── 04_arsitektur_tinyml_dan_evaluasi_model.md
│       └── 05_kontrak_integrasi_engineer_dan_fullstack.md
├── notebooks/
│   └── 01_sos_tinyml_experiment.ipynb                  # Notebook eksperimen interaktif (visualisasi, training, export)
├── src/                                                # Pipeline Python Divisi AI
│   ├── config.py                                       # Konfigurasi tunggal (50Hz, window, fitur, BPM rules)
│   ├── features.py                                     # Ekstraksi 34 fitur IMU (1:1 parity dengan C++)
│   ├── collect_serial.py                               # Rekam data primer dari ESP32-S3 via Serial USB -> CSV
│   ├── generate_synthetic_data.py                      # Generator data sintetis BMI160 untuk verifikasi pipeline
│   ├── preprocess.py                                   # Cleaning, sliding window, ekstraksi features.csv
│   ├── train_benchmark.py                              # Benchmark GroupKFold + Confusion Matrix + FAR per ADL
│   ├── export_tinyml.py                                # Konversi RandomForest .joblib -> firmware_ai/sos_model.h
│   └── verify_cpp_parity.py                            # Uji parity Python vs C++ otomatis menggunakan g++
├── firmware_ai/                                        # Output C++ siap pakai untuk Divisi Engineer
│   ├── sos_features.h                                  # Ekstraksi 34 fitur C++ zero-dependency
│   ├── sos_model.h                                     # Model TinyML Random Forest auto-generated
│   ├── esp32_s3_data_collector.ino                     # Contoh firmware 50 Hz untuk sesi collecting dataset
│   └── esp32_s3_sos_inference.ino                      # Contoh firmware inferensi TinyML + LED/Buzzer + MQTT JSON
├── data/
│   ├── raw/                                            # Dataset mentah CSV per sesi/subjek
│   └── processed/                                      # features.csv hasil windowing & ekstraksi fitur
└── outputs/
    ├── models/                                         # random_forest_tiny.joblib
    └── reports/                                        # benchmark_summary.csv/json, false_alarm_by_adl.csv, grafik PNG
```

---

## Dokumentasi PR Minggu 1 (Siap Share ke Tim & Proposal)

1. [01 — Studi Literatur & Referensi Dataset Eksternal](docs/ai/01_studi_literatur_dan_dataset_eksternal.md)
2. [02 — Analisis 4 Kandidat Gesture SOS & Keputusan Final](docs/ai/02_kandidat_gesture_sos_dan_keputusan.md)
3. [03 — Rancangan Collecting Dataset & Spesifikasi Sensor BMI160](docs/ai/03_rancangan_collecting_dataset_dan_spesifikasi_sensor.md)
4. [04 — Arsitektur TinyML, Ekstraksi 34 Fitur, & Metode Evaluasi](docs/ai/04_arsitektur_tinyml_dan_evaluasi_model.md)
5. [05 — Kontrak Integrasi untuk Divisi Engineer & Fullstack](docs/ai/05_kontrak_integrasi_engineer_dan_fullstack.md)

---

## Quickstart (Menjalankan Pipeline AI)

### 1. Setup Virtual Environment

```powershell
# Menggunakan uv (disarankan)
uv venv .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt

# Atau menggunakan pip standar
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

### 2. Verifikasi Pipeline End-to-End (Data Sintetis)

```powershell
# 1. Buat dataset sintetis BMI160 (6 subjek, 1 SOS + 8 ADL)
.venv\Scripts\python.exe -m src.generate_synthetic_data

# 2. Preprocessing + sliding window (2s, overlap 50%) + ekstraksi 34 fitur
.venv\Scripts\python.exe -m src.preprocess

# 3. Benchmark ML klasik (GroupKFold per subjek) + simpan model & grafik evaluasi
.venv\Scripts\python.exe -m src.train_benchmark

# 4. Export model Random Forest ke C++ header zero-dependency (firmware_ai/sos_model.h)
.venv\Scripts\python.exe -m src.export_tinyml

# 5. Verifikasi 100% parity antara Python (scikit-learn) dan C++ (g++)
.venv\Scripts\python.exe -m src.verify_cpp_parity
```

### 3. Alur Saat Data Primer ESP32-S3 Sudah Siap (Minggu 2–3)

1. Hapus data sintetis sementara di `data/raw/` (`synth_*.csv`).
2. Flash `firmware_ai/esp32_s3_data_collector.ino` (disesuaikan driver BMI160 dari Divisi Engineer) ke ESP32-S3 SuperMini.
3. Rekam data primer via Serial USB:
   ```powershell
   # Rekam 10 klip SOS (masing-masing 2.5 detik per tekan Enter)
   .venv\Scripts\python.exe -m src.collect_serial --port COM5 --subject S01 --activity sos_wrist_twist --mode clip --clips 10 --duration 2.5

   # Rekam aktivitas normal (ADL) kontinu 30 detik
   .venv\Scripts\python.exe -m src.collect_serial --port COM5 --subject S01 --activity adl_walking --mode continuous --duration 30
   ```
4. Jalankan ulang langkah `preprocess` → `train_benchmark` → `export_tinyml` → `verify_cpp_parity`.
5. Serahkan `firmware_ai/sos_features.h` dan `firmware_ai/sos_model.h` yang sudah ter-update ke Divisi Engineer.

---

## Panduan Singkat Integrasi Antardivisi

- **Untuk Divisi Engineer (Tyas & Kenji):**
  - Cukup salin `firmware_ai/sos_features.h` dan `firmware_ai/sos_model.h` ke folder project Arduino IDE / PlatformIO (tidak perlu install library ML tambahan).
  - Lihat contoh pemakaian lengkap di `firmware_ai/esp32_s3_sos_inference.ino`.
- **Untuk Divisi Fullstack (Alif, Dapin, Bob):**
  - Struktur topik MQTT (`smart-sos/device/<id>/alert` & `/telemetry`) dan format JSON (`sos_detected`, `gesture`, `confidence`, `urgency`, `bpm`, `bpm_valid`, `inference_ms`, `model_version`) tercantum lengkap di [Kontrak Integrasi](docs/ai/05_kontrak_integrasi_engineer_dan_fullstack.md).

---

## Status Verifikasi Saat Ini

- **Pipeline Sintetis (6 subjek, 990 windows):** `RandomForest_Tiny` (20 trees, max_depth 7) tervalidasi dengan `GroupKFold` dan menghasilkan `outputs/reports/confusion_matrix.png`, `feature_importance.png`, `benchmark_summary.csv`, serta `false_alarm_by_adl.csv`.
- **Ukuran Model TinyML (`firmware_ai/sos_model.h`):** **5.12 KB** (20 trees, 76 total nodes, zero-dependency).
- **Parity Python vs C++ (`g++ -O2 -std=c++17`):** **80/80 (100.00%)** identik, selisih probabilitas maksimum `0.0000000`.
