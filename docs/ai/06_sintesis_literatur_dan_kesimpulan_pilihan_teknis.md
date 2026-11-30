# 06. Sintesis Seluruh Referensi Literatur & Kesimpulan Pilihan Teknis (Model, Library, & Arsitektur)

> **Proyek:** Smart SOS Gesture Wristband — Kelompok 2 (IoT × Machine Learning)  
> **Disusun oleh:** Divisi AI (Burhan, Rasya, Harun) | **PM:** Yasir  
> **Sumber Referensi:** 7 Klaster Literatur Lengkap di [`MASTER_LITERATUR_PROJECT_IOT_GELANG_SOS.md`](../MASTER_LITERATUR_PROJECT_IOT_GELANG_SOS.md) (33 paper internasional & nasional SINTA, 2021–2026)  
> **Tujuan Dokumen:** Menarik **kesimpulan teknis berbasis bukti ilmiah** untuk setiap keputusan yang diambil pada proyek ini — mulai dari pemilihan **model ML**, **library & toolchain**, **parameter sensor & fitur**, **fusi Heartbeat (BPM)**, hingga **protokol IoT & database**.

---

## 1. Peta Ringkas 7 Klaster Referensi → Keputusan Proyek Kita

| Klaster Literatur | Inti Temuan dari Referensi | Keputusan Final Proyek Kita |
| :--- | :--- | :--- |
| **Klaster 1:** Use-Case Wearable SOS *(Moreno 2024, Carvalho 2026, Giawa 2025, Doukaga 2024, Pan 2026)* | 88% pengguna dalam situasi panik/terbatas gagal mengakses HP atau tombol kecil; perangkat gelang *screenless* jauh lebih cepat diaktifkan. | Form-factor **gelang tanpa layar** dengan aktivasi gestur **Triple Wrist Twist** + umpan balik lokal **LED & Buzzer**. |
| **Klaster 2:** TinyML & Random Forest di ESP32 *(Ali & Akhtar 2026, Abadade 2023, Ray 2021, Tsoukas 2024, Harun 2026)* | Benchmark langsung di ESP32 membuktikan **Random Forest** meraih akurasi tertinggi (**97.8%**) dengan latensi **~3.8 ms**, SRAM **~8 KB**, dan arus jauh lebih rendah dari 1D-CNN/LSTM. | Memilih **Random Forest (`RandomForest_Tiny`)** sebagai model utama (di-benchmark vs DT, Extra Trees, Linear SVM, LogReg), diekspor ke **Pure C++ Header zero-dependency (`sos_model.h`)**. |
| **Klaster 3:** Ekstraksi Fitur, Sliding Window, & Reduksi False Alarm *(Šeketa 2021, Le 2022, Guo & Nakayama 2025, Zhang 2021, Campanella 2024)* | Panjang *window* optimal **2.0 detik** dengan **50% overlap** pada **50 Hz**; fitur **SVM, Peak, Variance/Std, RMS, ZCR** paling kuat menekan ADL; wajib `class_weight="balanced"` untuk data *imbalanced*. | Sampling **50 Hz**, window **100 sampel (2.0s)**, stride **50 sampel (1.0s)**, **38 fitur statistik ringan**, `class_weight="balanced"`, dan validasi **GroupKFold per subjek**. |
| **Klaster 4:** Multi-Sensor Fusion IMU + Heartbeat *(Shukla 2026, IRJMETS 2026, Priya 2026, Pavithra 2026, Sheet 2026)* | Sensor optik PPG/Heartbeat sangat rentan *motion artifact* saat tangan bergerak aktif, namun sangat akurat (**98.4%**) saat tangan diam; logika fusi menurunkan *false alarm* hingga **42%**. | **TinyML murni dari 6-axis IMU (GY-87 (MPU6050 + HMC5883L))** agar cepat & bebas *motion artifact*; **Heartbeat (BPM)** dipakai sebagai **verifikasi sekunder (*rule-based urgency*)** (`NORMAL` / `HIGH` / `CRITICAL`). |
| **Klaster 5:** Integrasi IoT, Cloud, & Notifikasi *(Lubis & Basri 2026, Efendi 2025, Sanyod 2025, Rajathi & Kumar 2026, Kumar 2025)* | Arsitektur 3-layer (Edge → Network → Cloud/Dashboard) dengan ESP32 + Firebase/MQTT terbukti mencapai latensi notifikasi **< 5 detik** (4.2s pada Lubis & Basri 2026). | Mengintegrasikan **ESP32-S3 SuperMini → MQTT / Firebase Realtime Database (`smart-sos-wistband`, Singapore)** → Dashboard & Notifikasi Telegram/WA. |
| **Klaster 6:** Ekspansi Suara / Graded Alert *(Danole 2026, Savaram 2025, Bhaganagare 2025)* | Verifikasi lokal (*graded alert*) memangkas hingga **78% false alarm** sebelum notifikasi keluar; fitur suara (*Keyword Spotting*) potensial di ESP32-S3. | Menerapkan **konfirmasi lokal LED + Buzzer + Cooldown 10 detik** saat ini; *Keyword Spotting* suara dicatat sebagai saran pengembangan Bab 5. |
| **Klaster 7:** Jurnal Nasional Indonesia SINTA *(Lubis & Basri 2026, Bimantara 2026, Anggraeni 2025, Gusriyani & Evita 2026, KST Jurnal 2026)* | Mengonfirmasi kelayakan implementasi TinyML + IMU + notifikasi Telegram di ESP32 secara lokal di Indonesia dengan akurasi **96.6%** dan stabilitas memori tinggi. | Menjadi pembanding empiris nasional untuk bab Hasil & Pembahasan serta validasi konteks sosial Indonesia. |

---

## 2. Kesimpulan Pemilihan Model Machine Learning

Mengacu langsung pada hasil eksperimen komparatif **Ali & Akhtar (2026, *Discover IoT*)**, **Abadade et al. (2023, *IEEE Access*)**, dan **Le et al. (2022, *Electronics*)**:

| Kandidat Model | Akurasi Literatur (ESP32) | Latensi Inferensi | SRAM / Flash | Alasan Dipakai / Ditolak di Proyek Kita |
| :--- | :---: | :---: | :---: | :--- |
| **Random Forest *(Model Utama)*** | **97.8%** | **~1–4 ms** | **~8 KB / ~7–25 KB** | **DIPILIH.** *Pareto-optimal* antara akurasi tinggi, tahan *noise* & *outlier* IMU, tidak butuh *feature scaling* di MCU, dan sangat hemat baterai. Hasil tuning kita (`15 trees, max_depth=4`) hanya berukuran **7.31 KB**! |
| **Decision Tree (Tunggal)** | 94.2% | ~1.2 ms | < 3 KB / < 10 KB | **DIPAKAI SEBAGAI BASELINE.** Paling ringan, tetapi rentan *overfitting* pada subjek baru (terbukti di benchmark kita *recall* turun ke 97.9%). |
| **Extra Trees** | ~97% | ~2–4 ms | ~8 KB / ~10–25 KB | **DIPAKAI SEBAGAI PEMBANDING.** Sangat kuat & mirip Random Forest, cocok untuk benchmark di notebook. |
| **Linear SVM & Logistic Regression** | ~91–95% | < 0.5 ms | < 2 KB | **DIPAKAI SEBAGAI PEMBANDING LINEAR.** Butuh `StandardScaler` tambahan di C++ dan kurang fleksibel jika pola data real non-linear. |
| **1D-CNN (TFLite Micro INT8)** | 95.5% | ~22 ms | ~45 KB / ~180 KB | **TIDAK DIPILIH UNTUK DEPLOYMENT UTAMA.** Membutuhkan runtime TFLite Micro yang besar, konsumsi arus ~2.5× lebih boros (~110 mA), dan rawan *overfitting* pada dataset primer kecil (6–8 subjek). |
| **LSTM / GRU** | 93.8% | ~68 ms | > 120 KB / > 400 KB | **DITOLAK.** Risiko *Out-of-Memory* (OOM) tinggi, latensi lambat, dan terlalu boros daya untuk baterai gelang kecil. |

### Kesimpulan Metodologi Pelatihan yang Wajib Dipakai
1. **Validasi Wajib `GroupKFold` per `subject_id`** *(Zhang et al., 2021)* — mencegah *data leakage* akibat *sliding window* bertumpuk dari subjek yang sama.
2. **Penanganan Imbalance (`class_weight="balanced"`)** — karena rasio kejadian SOS vs aktivitas harian normal bersifat sangat timpang (~1:5 sampai 1:10).
3. **Hyperparameter Tuning + Threshold Optimization** — tidak memakai threshold default `0.5` atau `0.65` secara membabi-buta, melainkan memilih titik optimal dari kurva **Precision-Recall** (pada uji kita menaikkan CV F1 dari `0.9733` → `1.0000` pada threshold `0.533`).

---

## 3. Kesimpulan Pemilihan Library & Toolchain

Berdasarkan kajian toolchain TinyML oleh **Tsoukas et al. (2024, *ACM Computing Surveys*)** dan kebutuhan integrasi paralel antardivisi (AI ↔ Engineer ↔ Fullstack):

| Kebutuhan | Library / Tool Terpilih | Alternatif yang Dibandingkan | Alasan Memilih Ini |
| :--- | :--- | :--- | :--- |
| **Training & Evaluasi ML (Python)** | **`scikit-learn`**, **`numpy`**, **`pandas`**, **`scipy`** | PyTorch, TensorFlow/Keras | Standar industri untuk ML klasik tabular, cepat dilatih di laptop biasa (< 5 detik), mendukung `GroupKFold`, `learning_curve`, `roc_curve`, dan `precision_recall_curve`. |
| **Visualisasi & Eksperimen** | **`matplotlib`** + **Jupyter Notebook (`.ipynb`)** | Seaborn, Plotly | Ringan, grafiknya mudah diekspor ke PNG resolusi tinggi untuk laporan/PPT dan langsung tampil *inline* di `.ipynb`. |
| **Serialisasi Model Python** | **`joblib`** | `pickle` | Lebih efisien menyimpan array NumPy milik `scikit-learn`. |
| **Pengambilan Data Sensor** | **`pyserial`** | Arduino Serial Monitor manual | Mengotomatiskan pelabelan (`label`, `activity`, `subject_id`), pengecekan sampling rate 50 Hz, serta mode klip (`--mode clip`) untuk SOS. |
| **Export TinyML ke ESP32-S3** | **Custom Pure C++ Generator (`src/export_tinyml.py`)** | `emlearn`, `micromlgen`, Edge Impulse, TFLite Micro | Menghasilkan **zero-dependency C++ header (`sos_model.h` & `sos_features.h`)** yang hanya butuh `<math.h>`, mendukung **`predict_proba()`** persis `scikit-learn`, kompatibel 100% di Arduino IDE & PlatformIO, dan bisa diverifikasi parity 1:1 lewat `g++` (**100.00% identik**). |
| **Database & Integrasi Cloud** | **Firebase Realtime Database (`smart-sos-wistband`, Singapore)** + **MQTT** | MySQL/PostgreSQL saja, HTTP polling | Latensi sub-detik untuk monitoring *real-time* (Lubis & Basri, 2026), gratis di *Spark Plan*, mendukung validasi skema di `database.rules.json`, serta mudah diakses dari Python (`urllib`), Node.js, maupun ESP32-S3. |
| **Otomasi Perintah Tim** | **Node.js `package.json` (`npm run ...`)** + **`uv`** | Mengetik perintah Python panjang manual | Mempersingkat seluruh alur kerja (`npm run ai:all`, `npm run firebase:test`, `npm run notebook:run`) dan otomatis mengatur `OPENBLAS_NUM_THREADS=1` agar bebas error di Windows. |

---

## 4. Kesimpulan Penyelarasan Hardware (Literatur vs Rencana Kerja)

| Komponen | Umum di Literatur (2021–2026) | Pilihan Aktual Proyek Kita | Justifikasi Teknis |
| :--- | :--- | :--- | :--- |
| **Mikrokontroler** | ESP32-WROOM / ESP32-C3 | **ESP32-S3 SuperMini** | Ukuran fisik super ringkas untuk gelang, Dual-Core Xtensa LX7 240 MHz + 512 KB SRAM (jauh lebih lega dari ESP32-C3). |
| **Sensor IMU 6-Axis** | MPU6050 | **GY-87 (MPU6050 + HMC5883L)** | Sama-sama 6-axis IMU (`ax, ay, az, gx, gy, gz` via I2C), namun GY-87 (MPU6050 + HMC5883L) dirancang khusus untuk *wearable* dengan konsumsi arus lebih rendah dan *noise floor* stabil. |
| **Sensor Detak Jantung** | MAX30102 | **Sensor Heartbeat (PPG)** | Tetap menerapkan prinsip mitigasi *motion artifact* (IRJMETS 2026; Shukla 2026): pembacaan BPM dipakai sebagai verifikasi urgensi sekunder pasca-gestur. |
| **Aktuator Lokal** | Buzzer / Haptic Motor | **LED + Buzzer** | Memberikan umpan balik visual & audio langsung saat SOS terpicu. |

---

## 5. Kesimpulan Akhir (Siap Kutip untuk Proposal & Presentasi)

> Berdasarkan sintesis 33 referensi dari 7 klaster literatur (2021–2026), arsitektur paling optimal untuk **Smart SOS Gesture Wristband** adalah **TinyML berbasis Random Forest (`15 trees, max_depth=4`)** yang dilatih pada **38 fitur statistik ringan** dari sensor **GY-87 (MPU6050 + HMC5883L) (50 Hz, *sliding window* 2.0 detik, *overlap* 50%)** untuk mengenali gestur **Triple Wrist Twist**. Model diekspor menjadi **header C++ zero-dependency (`7.31 KB`, parity 100%)** untuk inferensi lokal pada **ESP32-S3 SuperMini**, dipadukan dengan **verifikasi sekunder berbasis Heartbeat (BPM)** guna menghindari *motion artifact* PPG, serta terhubung ke **MQTT dan Firebase Realtime Database (`asia-southeast1`)** untuk pemantauan dan notifikasi darurat secara *real-time*.
