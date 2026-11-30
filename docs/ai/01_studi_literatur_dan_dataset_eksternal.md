# 01. Studi Literatur & Referensi Dataset Eksternal — Divisi AI

> **Proyek:** Smart SOS Gesture Wristband (Kelompok 2 — IoT × Machine Learning)  
> **Divisi:** AI (Koordinator: Burhan | Anggota: Rasya, Harun)  
> **Target Hardware Terkunci:** ESP32-S3 SuperMini + GY-87 (MPU6050 + HMC5883L) + Sensor Heartbeat (PPG) + LED & Buzzer + MQTT  
> **Status:** Deliverable PR Minggu 1 (10–16 November 2026)

---

## 1. Ringkasan Studi Literatur

Studi literatur disusun dari kumpulan referensi pada direktori [MASTER_LITERATUR_PROJECT_IOT_GELANG_SOS.md](../MASTER_LITERATUR_PROJECT_IOT_GELANG_SOS.md) (7 klaster) dan disesuaikan dengan arsitektur hardware terbaru (**ESP32-S3 SuperMini + GY-87 (MPU6050 + HMC5883L) + Heartbeat + MQTT**).

> **Catatan Penyelarasan Hardware:** Sebagian besar literatur wearable 2021–2026 menggunakan sensor IMU 6-axis **MPU6050** dan mikrokontroler **ESP32/ESP32-C3**. Secara prinsip sinyal inersial (3-axis accelerometer + 3-axis gyroscope), **GY-87 (MPU6050 + HMC5883L)** bersifat 100% analog dengan MPU6050 namun lebih hemat daya dan memiliki *noise floor* yang baik untuk wearable. Sementara **ESP32-S3 SuperMini** (Dual-core Xtensa LX7 240 MHz, 512 KB SRAM) memiliki kapasitas komputasi lebih lega daripada ESP32-C3 sehingga seluruh model TinyML berbasis ML klasik dapat berjalan dengan latensi < 5 ms.

### 1.1 Matriks Temuan Kunci Literatur

| Klaster & Fokus | Referensi Utama | Temuan Kunci & Metrik Empiris | Implikasi ke Desain AI Kita |
| :--- | :--- | :--- | :--- |
| **Urgensi Wearable SOS Tanpa Layar** | Moreno et al. (2024, *Gerontechnology*); Carvalho (2026, *CiencIPCA*); Danole et al. (2026, *IJRASET*) | 88% pengguna dalam kondisi panik/terbatas kesulitan mengakses HP atau tombol kecil. Skema wearable *screenless* dengan verifikasi lokal menekan *false alarm* hingga 78%. | Gelang harus bekerja pasif tanpa layar, mengenali gestur darurat otomatis, dan memberi umpan balik lokal (LED + Buzzer). |
| **TinyML Klasik vs Deep Learning di ESP32** | Ali & Akhtar (2026, *Discover IoT*); Abadade et al. (2023, *IEEE Access*); Tsoukas et al. (2024, *ACM CSUR*) | Benchmark langsung di ESP32: **Random Forest** meraih akurasi **97.8%** dengan latensi **~3.8 ms**, SRAM **~8 KB**, Flash **< 25 KB**; jauh lebih hemat daripada 1D-CNN (~22 ms, ~45 KB SRAM) dan LSTM (~68 ms, >120 KB SRAM). | Mengunci **Machine Learning Klasik** (Random Forest sebagai kandidat utama, dibandingkan dengan Decision Tree, Extra Trees, Linear SVM, dan Logistic Regression) yang diekspor ke C++ header murni tanpa runtime berat. |
| **Sliding Window & Ekstraksi Fitur ADL** | Šeketa et al. (2021, *Sensors*); Le et al. (2022, *Electronics*); Guo & Nakayama (2025, *Sensors*) | Panjang *window* optimal **2.0 detik** dengan *overlap* **50%** pada sampling **50 Hz**. Fitur paling determinan memisahkan anomali dari ADL adalah *Signal Vector Magnitude* (SVM), *peak*, *variance/std*, RMS, dan *zero/mean crossing rate*. | Menggunakan sampling **50 Hz**, *window* **2.0 detik (100 sampel)**, *stride* **1.0 detik (50 sampel)**, dan fitur statistik domain waktu + frekuensi ringan. |
| **Penanganan Imbalance & False Alarm ADL** | Zhang et al. (2021, *Sensors*); Campanella et al. (2024, *IEEE Sensors J.*) | Aktivitas harian (*Activities of Daily Living* / ADL) jauh lebih dominan daripada kejadian darurat. `class_weight="balanced"` dan evaluasi berbasis subjek (*subject-independent split*) wajib dipakai. | Menggunakan `class_weight="balanced"`, **GroupKFold (Leave-One-Subject-Out)** agar tidak *data leakage*, serta mengukur **False Alarm Rate (FAR)** per kategori ADL. |
| **Multi-Sensor & Mitigasi Motion Artifact PPG** | Shukla (2026, *IJRASET*); IRJMETS Review (2026); Lubis & Basri (2026, *JSSR*) | Sensor optik detak jantung (PPG/Heartbeat) sangat rentan terhadap *motion artifact* saat tangan bergerak cepat dan butuh waktu stabilisasi ~5–8 detik. | **Model TinyML murni memakai 6-axis IMU (GY-87 (MPU6050 + HMC5883L))** agar cepat & bebas *motion artifact*. Sensor Heartbeat (BPM) dipakai sebagai **verifikasi sekunder (*rule-based urgency*)** pada payload MQTT setelah gestur terdeteksi. |

---

## 2. Referensi Dataset Eksternal

Meskipun proyek ini **wajib menggunakan data primer** hasil eksperimen kelompok (sesuai Batasan Proyek), dataset eksternal berikut menjadi rujukan standar untuk: (1) validasi desain fitur IMU pergelangan tangan, (2) daftar aktivitas harian penjebak (*hard-negative ADL*), dan (3) *pre-validation* pipeline sebelum hardware selesai dirakit.

| No | Nama Dataset | Sensor & Penempatan | Sampling Rate | Isi Aktivitas / Kelas | Relevansi ke Proyek Kita |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **WISDM Smartphone & Smartwatch Activity and Biometrics Dataset** (UCI ML Repo) | 3-axis Accel + 3-axis Gyro pada **Smartwatch (pergelangan tangan)** | 20 Hz | 18 aktivitas (jalan, lari, mengetik, menulis, makan, tepuk tangan, menggosok gigi, dll.) dari 51 partisipan | Sumber daftar aktivitas ADL penjebak (*hard-negative*) pergelangan tangan yang paling relevan. |
| 2 | **UCI HAPT / HAR Dataset** | 3-axis Accel + 3-axis Gyro | 50 Hz | 6 aktivitas dasar + 6 transisi postural (30 subjek) | Referensi standar sampling **50 Hz**, *sliding window* 2.56s (50% overlap), dan ekstraksi fitur domain waktu. |
| 3 | **SisFall Dataset** | 3-axis Accel + 3-axis Gyro | 200 Hz (bisa di-*downsample* ke 50 Hz) | 19 tipe ADL + 15 tipe kejadian jatuh (38 subjek) | Rujukan metodologi evaluasi sensitivitas vs spesifisitas dan reduksi *false positive*. |
| 4 | **MobiAct v2.0** | 3-axis Accel + 3-axis Gyro | 50–200 Hz | 12 ADL + 4 tipe fall (66 subjek) | Rujukan fitur SVM & *Random Forest* (F1-score > 96% pada Le et al., 2022). |
| 5 | **Opportunity Activity Recognition Dataset** | Multi-IMU termasuk **wrist IMU** | 30 Hz | Gerakan tangan/lengan *fine-grained* (membuka pintu, mengambil gelas, mengelap meja, dll.) | Referensi membedakan gerakan tangan disengaja vs interaksi objek sehari-hari. |

### Strategi Pemanfaatan Dataset
1. **Tahap Pengembangan Pipeline (Minggu 1–2 awal):** Menggunakan *synthetic dataset generator* (`src/generate_synthetic_data.py`) yang meniru karakteristik fisik GY-87 (MPU6050 + HMC5883L) @ 50 Hz untuk memverifikasi seluruh alur training, evaluasi, dan ekspor C++ TinyML.
2. **Tahap Pengumpulan & Training Utama (Minggu 2–3):** Menggunakan **100% data primer** dari gelang ESP32-S3 + GY-87 (MPU6050 + HMC5883L) hasil eksperimen tim agar karakteristik orientasi casing, *noise floor* GY-87 (MPU6050 + HMC5883L), dan variasi gerakan pengguna nyata terekam akurat.
