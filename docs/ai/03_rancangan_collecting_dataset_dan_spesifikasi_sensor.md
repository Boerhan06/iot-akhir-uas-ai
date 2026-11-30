# 03. Rancangan Collecting Dataset & Spesifikasi Sensor — Divisi AI

> **Proyek:** Smart SOS Gesture Wristband  
> **Koordinasi:** Divisi AI (Burhan, Rasya, Harun) ↔ Divisi Engineer (Tyas, Kenji, dkk.)  
> **Status:** Deliverable PR Minggu 1 — Panduan Teknis Pengambilan Data

---

## 1. Spesifikasi Sensor & Parameter Pembacaan (Untuk Divisi Engineer)

Agar data training di Python dan inferensi *real-time* di ESP32-S3 **100% konsisten**, Divisi Engineer wajib menyetel GY-87 (MPU6050 + HMC5883L) dengan konfigurasi berikut:

| Parameter | Nilai Terkunci | Alasan Teknis |
| :--- | :--- | :--- |
| **Sensor IMU** | **GY-87 (MPU6050 + HMC5883L)** (6-axis: 3-axis Accel + 3-axis Gyro) | Sesuai BOM Rencana Kerja terbaru. |
| **Rentang Accelerometer** | **±8 g** | Cukup lebar untuk menangkap hentakan/ayunan keras (hingga 8g) tanpa *clipping*, tetapi tetap presisi untuk gravitasi 1g. |
| **Rentang Gyroscope** | **±500 °/s (dps)** | Gerakan *Triple Wrist Twist* cepat mencapai ±250–450 °/s; rentang ±500 dps mencegah saturasi. |
| **Satuan Output** | Accel dalam **$g$** (float), Gyro dalam **°/s** (float) | Lebih mudah dibaca, independen dari bit-shift register mentah jika driver berubah. |
| **Sampling Rate ($f_s$)** | **50 Hz** (interval tepat **20 ms**) | Standar literatur HAR/wearable (Šeketa et al., 2021; UCI HAR); menangkap frekuensi gerak manusia (< 20 Hz) sesuai teorema Nyquist tanpa membebani CPU. |
| **Panjang Sliding Window** | **2.0 detik (100 sampel)** | Menangkap penuh 1 siklus *Triple Wrist Twist* (~1.5–2.0 detik). |
| **Step / Overlap** | **1.0 detik (50 sampel, overlap 50%)** | Memberikan respons deteksi maksimal 1 detik setelah gestur selesai. |
| **Orientasi Pemasangan** | Konsisten di punggung pergelangan tangan (sumbu X sejajar lengan bawah, Z menghadap keluar/atas) | Orientasi pemasangan pada casing 3D harus didokumentasikan dan konsisten saat *collecting* maupun pemakaian. |
| **Baud Rate Serial (Collecting)** | **115200 bps** (atau 230400 bps) | Cukup cepat untuk mengirim 50 baris CSV/detik tanpa *buffer overflow*. |

---

## 2. Format Data CSV (Standar Collecting)

Selama sesi pengambilan data, ESP32-S3 mencetak 1 baris per sampel (setiap 20 ms) ke Serial USB dengan format:

```csv
timestamp_ms,ax,ay,az,gx,gy,gz
10020,0.0124,-0.0451,0.9872,1.25,-0.80,0.42
10040,0.0189,-0.0510,0.9810,2.10,-1.15,0.65
```

Script Python `src/collect_serial.py` akan menangkap stream Serial tersebut dan otomatis menambahkan kolom metadata ke file CSV tersimpan di `data/raw/`:

```csv
timestamp_ms,ax,ay,az,gx,gy,gz,label,activity,subject_id,session_id
10020,0.0124,-0.0451,0.9872,1.25,-0.80,0.42,1,sos_wrist_twist,S01,20261118_140501
```

### Aturan Penamaan File Raw CSV
Format: `<subject_id>_<activity>_<YYYYMMDD_HHMMSS>.csv`  
Contoh:
- `S01_sos_wrist_twist_20261118_140501.csv`
- `S01_adl_walking_20261118_141022.csv`

---

## 3. Rancangan Skenario Collecting Dataset

### 3.1 Jumlah Partisipan & Variasi
- **Target Partisipan:** Minimal **6–8 orang** (seluruh anggota kelompok yang tersedia dari Divisi AI, Engineer, dan Fullstack).
- **Variasi Pemakaian:** Tangan dominan & non-dominan (atau seragam di pergelangan kiri sesuai standar jam tangan — **disarankan seragam di tangan kiri** untuk prototipe UAS, plus 20% uji tangan kanan jika ingin lebih general).
- **Variasi Posisi Tubuh saat SOS:** Duduk, berdiri, dan tangan bertumpu di meja.

### 3.2 Target Kuota Rekaman per Partisipan

| Kelas | Sub-Aktivitas (`activity`) | Durasi / Pengulangan per Subjek | Estimasi Window (2s, 50% overlap) per Subjek | Total Estimasi (6 Subjek) |
| :--- | :--- | :--- | :--- | :--- |
| **SOS (`1`)** | `sos_wrist_twist` | **20–25 kali pengulangan** (tiap repetisi ~2–3 detik, jeda diam 2 detik antar repetisi, direkam per sesi 10 repetisi) | ~40–50 window | **~240–300 window** |
| **Normal (`0`)** | `adl_idle` | 30 detik (duduk, berdiri, tangan rileks) | ~29 window | ~174 window |
| **Normal (`0`)** | `adl_walking` | 45 detik (jalan santai & agak cepat) | ~44 window | ~264 window |
| **Normal (`0`)** | `adl_typing` | 30 detik (mengetik laptop & main HP) | ~29 window | ~174 window |
| **Normal (`0`)** | `adl_eating` | 30 detik (simulasi makan & angkat gelas) | ~29 window | ~174 window |
| **Normal (`0`)** | `adl_reaching` | 30 detik (ambil & taruh barang di meja) | ~29 window | ~174 window |
| **Normal (`0`)** | `adl_waving` *(Hard Negative)* | 20 detik (melambai tangan) | ~19 window | ~114 window |
| **Normal (`0`)** | `adl_clapping` *(Hard Negative)* | 20 detik (bertepuk tangan / menepuk bahu) | ~19 window | ~114 window |
| **Normal (`0`)** | `adl_writing` *(Hard Negative)* | 30 detik (menulis, memutar kunci/gagang) | ~29 window | ~174 window |
| **TOTAL** | **1 SOS + 8 ADL** | **~5–6 menit aktif per subjek** | **~270 window/subjek** | **~1.600+ window total** |

> **Rasio Kelas:** Sekitar **1 : 5** (SOS : Normal). Ini realistis mencerminkan kondisi nyata di mana aktivitas normal lebih banyak daripada darurat, dan ditangani saat training menggunakan `class_weight="balanced"`.

### 3.3 Protokol Pelaksanaan Sesi Collecting (SOP Lapangan)
1. **Kalibrasi Awal:** Letakkan gelang diam di atas meja datar selama 3 detik untuk memastikan pembacaan gravitasi `az ≈ 1.0g` dan gyro mendekati `0 °/s`.
2. **Pemasangan:** Pasang gelang cukup erat di pergelangan tangan kiri agar tidak melorot saat diputar.
3. **Rekam SOS per Klip (Event-Based):** Gunakan mode `--mode clip` pada `src/collect_serial.py` (merekam tepat **2.5 detik** per tekan Enter) sehingga tidak ada fase diam panjang yang salah dilabeli sebagai `SOS`.
4. **Rekam ADL secara Kontinu:** Gunakan mode `--mode continuous --duration 30` untuk merekam aktivitas normal tanpa putus.
5. **Quality Check:** Cek otomatis jumlah sampel per detik (harus ~50 Hz, tidak ada *NaN* atau nilai *stuck* nol terus-menerus).

---

## 4. Pembagian Tugas Internal Divisi AI (Minggu 1–4)

| Anggota | Tanggung Jawab Utama |
| :--- | :--- |
| **Burhan (Koordinator)** | Arsitektur pipeline AI, spesifikasi fitur & integrasi dengan Engineer/Fullstack, kode training & exporter TinyML (`sos_model.h`), review akhir & evaluasi. |
| **Rasya** | Pendalaman studi literatur, manajemen SOP & eksekusi *collecting dataset* bersama Engineer, *data cleaning* & pelabelan CSV. |
| **Harun** | Eksperimen *hyperparameter tuning* model ML klasik, analisis *confusion matrix* & *false alarm* per ADL, penyusunan grafik/tabel evaluasi laporan. |
