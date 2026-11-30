# 04. Arsitektur TinyML, Ekstraksi Fitur, & Metode Evaluasi — Divisi AI

> **Proyek:** Smart SOS Gesture Wristband  
> **Divisi:** AI (Burhan, Rasya, Harun)  
> **Target Deployment:** ESP32-S3 SuperMini (C++ Header Zero-Dependency)

---

## 1. Alur Pipeline End-to-End (Edge TinyML)

```mermaid
flowchart LR
    A["GY-87 (MPU6050 + HMC5883L)\n(50 Hz, ±8g, ±500 dps)"] --> B["Ring Buffer\nWindow 2.0s (100 sampel)\nStride 1.0s (50 sampel)"]
    B --> C["Feature Extraction (C++)\n38 Fitur Statistik Ringan"]
    C --> D["TinyML Classifier\nRandom Forest (sos_model.h)"]
    D --> E{"P(SOS) >= 0.65\n& Cooldown Ready?"}
    E -- "Tidak" --> F["Status: NORMAL\n(Standby)"]
    E -- "Ya" --> G["Aktifkan LED + Buzzer Lokal"]
    G --> H["Baca Heartbeat (BPM)\nRule-Based Urgency"]
    H --> I["Publish MQTT JSON\nke Broker & Dashboard"]
```

---

## 2. Rancangan Ekstraksi Fitur (38 Fitur Ringan — Identik Python & C++)

Seluruh fitur dipilih agar **ringan dihitung di ESP32-S3** (hanya operasi penjumlahan, perkalian, `sqrtf`, dan perbandingan — tanpa FFT berat) namun sangat diskriminatif terhadap gestur *Triple Wrist Twist*:

### 2.1 Sinyal Turunan (*Magnitude Signals*)
Untuk setiap sampel $i \in \{0, \dots, N-1\}$ ($N = 100$):
- **Accelerometer Signal Vector Magnitude (SVM):**
  $$\text{acc\_svm}_i = \sqrt{a_{x,i}^2 + a_{y,i}^2 + a_{z,i}^2}$$
- **Gyroscope Signal Vector Magnitude (SVM):**
  $$\text{gyro\_svm}_i = \sqrt{g_{x,i}^2 + g_{y,i}^2 + g_{z,i}^2}$$

### 2.2 Daftar 38 Fitur Ekstraksi

| Kelompok Sinyal | Fitur yang Diekstrak | Jumlah | Peran Membedakan SOS vs ADL |
| :--- | :--- | :---: | :--- |
| **Accelerometer per-sumbu (`ax, ay, az`)** | `mean`, `std`, `ptp` (*peak-to-peak* = max − min) | 9 | Menangkap orientasi pergelangan dan pembalikan gravitasi saat pronasi–supinasi. |
| **Gyroscope per-sumbu (`gx, gy, gz`)** | `mean`, `std`, `ptp`, `rms`, `zcr` (*zero-crossing rate*) | 15 | **Fitur paling krusial:** *Triple Wrist Twist* menghasilkan `std`, `rms`, `ptp`, dan `zcr` tinggi pada sumbu rotasi lengan. |
| **Accelerometer SVM (`acc_svm`)** | `mean`, `std`, `max`, `min`, `rms` | 5 | Memisahkan hentakan keras (tepuk tangan/jatuh) dari rotasi halus. |
| **Gyroscope SVM (`gyro_svm`)** | `mean`, `std`, `max`, `rms` | 4 | Menangkap intensitas rotasi total secara *orientation-invariant*. |
| **Rasio Rotasi terhadap Akselerasi** | `gyro_to_acc_energy_ratio` $= \frac{\text{gyro\_svm\_rms}}{\text{acc\_svm\_std} + 0.05}$ | 1 | **Fitur kunci anti-false-alarm:** sangat tinggi pada *wrist twist* (rotasi dominan), rendah pada jalan/tepuk tangan (translasi dominan). |
| **TOTAL** | | **34** | **Estimasi waktu ekstraksi di ESP32-S3: < 0.8 ms** |

---

## 3. Kandidat Algoritma Machine Learning Klasik

Seluruh kandidat berikut akan di-benchmark secara adil pada dataset yang sama menggunakan `src/train_benchmark.py`:

| No | Algoritma | Keunggulan di ESP32-S3 | Keterbatasan | Format Export C++ |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Random Forest (Kandidat Utama)** | Akurasi & generalisasi tinggi, tahan noise, tidak butuh scaling fitur, inferensi cepat (~1–4 ms), memori kecil (~10–25 KB Flash untuk 15–25 trees, max_depth 6–8). | Ukuran kode tumbuh seiring jumlah pohon & kedalaman. | Pure C++ `if/else` trees di `sos_model.h` (zero-dependency). |
| 2 | **Decision Tree (Tunggal)** | Paling ringan (< 2 KB Flash, < 0.2 ms), 100% mudah diinterpretasi. | Rentan *overfitting* pada subjek baru. | Pure C++ `if/else`. |
| 3 | **Extra Trees** | Serupa Random Forest dengan batas split acak (sering lebih tahan *variance*). | Sedikit lebih banyak node dibanding RF. | Pure C++ `if/else`. |
| 4 | **Linear SVM (Standardized)** | Sangat ringkas (hanya 34 bobot `float` + bias), inferensi < 0.1 ms. | Kurang akurat jika batas keputusan SOS vs ADL bersifat non-linear. | Dot-product C++. |
| 5 | **Logistic Regression (Standardized)** | Ringkas, menghasilkan probabilitas langsung. | Batas keputusan linear. | Dot-product + sigmoid C++. |

---

## 4. Peran Sensor Heartbeat (BPM) — Rule-Based Secondary Verification

Sesuai keputusan desain dan literatur (IRJMETS, 2026; Shukla, 2026), sensor Heartbeat **tidak dimasukkan ke input fitur Random Forest** karena:
1. Respons detak jantung memiliki jeda fisiologis (~5–15 detik), sedangkan gestur SOS selesai dalam 2 detik.
2. Pergerakan pergelangan tangan saat *Triple Wrist Twist* menimbulkan *motion artifact* kuat pada sensor optik (PPG).

Sebaliknya, BPM digunakan sebagai **konteks & pengklasifikasi tingkat urgensi (*rule-based*)** pada payload MQTT ketika `SOS` terdeteksi:
- **`CRITICAL`**: `SOS == true` DAN (`bpm > 110` [takikardia/panik] ATAU `bpm < 50` [bradikardia]), dengan syarat pembacaan BPM valid (`bpm_valid == true`, diukur saat tangan diam pasca-gestur).
- **`HIGH`**: `SOS == true` DAN BPM normal (`50 <= bpm <= 110`) atau `bpm_valid == false` (mis. sinyal PPG belum stabil).
- **`NORMAL`**: `SOS == false`.

---

## 5. Metode Evaluasi Model

Evaluasi tidak boleh hanya mengandalkan *random train/test split* karena *overlapping sliding windows* dari subjek yang sama akan menyebabkan *data leakage* (akurasi tampak 99% padahal gagal di orang baru).

### 5.1 Skema Validasi
- **GroupKFold / Leave-One-Subject-Out (LOSO) Cross-Validation:** Melatih model pada $K-1$ subjek dan menguji pada 1 subjek yang belum pernah dilihat model.
- **Holdout Test Set (Minggu 4):** Pengujian *live* pada subjek baru dan skenario aktivitas harian baru.

### 5.2 Metrik Evaluasi Utama
1. **Recall (Sensitivity) Kelas SOS** — Target $\ge 90\%$ (meminimalkan kejadian SOS terlewat / *False Negative*).
2. **Precision Kelas SOS** — Target $\ge 90\%$ (meminimalkan *False Positive*).
3. **F1-Score Kelas SOS** — Target $\ge 90\%$ (metrik seleksi model terbaik).
4. **False Alarm Rate (FAR) per Kategori ADL** — Menghitung berapa persen window dari tiap ADL (`walking`, `typing`, `waving`, `clapping`, dll.) yang salah diprediksi sebagai `SOS`. Target keseluruhan FAR $< 2\%$.
5. **Metrik Embedded (ESP32-S3):**
   - Waktu ekstraksi fitur + inferensi per window: Target **< 10 ms**.
   - Ukuran Flash header `sos_model.h`: Target **< 50 KB**.
   - **Python vs C++ Parity:** **100% identik** (verifikasi otomatis menggunakan `g++` pada seluruh data uji).
