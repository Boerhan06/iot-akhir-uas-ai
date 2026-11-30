# 02. Analisis Kandidat Gesture SOS & Keputusan Final — Divisi AI

> **Proyek:** Smart SOS Gesture Wristband  
> **Divisi:** AI (Burhan, Rasya, Harun)  
> **Status:** Deliverable PR Minggu 1 — Pemilihan Kandidat Gesture SOS

---

## 1. Kriteria Pemilihan Gesture SOS

Gesture SOS yang baik untuk gelang berbasis 6-axis IMU (GY-87 (MPU6050 + HMC5883L)) harus memenuhi 5 kriteria utama:
1. **Kemudahan Eksekusi (Ergonomi & Aksesibilitas):** Mudah diingat dan dilakukan cepat saat panik atau ruang gerak terbatas (misalnya di bengkel/lab, duduk, atau berbaring).
2. **Daya Pembeda dari ADL (*Low False Alarm*):** Memiliki pola sinyal accelerometer & gyroscope yang jarang muncul secara tidak sengaja pada aktivitas harian (berjalan, mengetik, makan, mengangkat barang, melambai, bertepuk tangan).
3. **Kejelasan Sinyal 6-Axis IMU:** Menghasilkan tanda tangan (*signature*) kuat pada sumbu Gyroscope dan/atau Accelerometer dalam jendela waktu ≤ 2 detik.
4. **Invarian terhadap Posisi Tubuh:** Tetap dapat dikenali baik saat berdiri, duduk, maupun posisi tangan ditekuk.
5. **Efisiensi Komputasi TinyML:** Dapat dibedakan dengan fitur statistik ringan tanpa memerlukan model Deep Learning berat.

---

## 2. Perbandingan 4 Kandidat Gesture SOS

| Aspek Penilaian | Kandidat A: **Triple Wrist Twist** *(Pronasi–Supinasi 3× Cepat)* | Kandidat B: **Rapid Triple Shake** *(Goyang Lengan 3× Cepat)* | Kandidat C: **Figure-8 / Pola 'S'** *(Menggambar Angka 8 di Udara)* | Kandidat D: **Double-Knock + Raise** *(Ketuk 2× lalu Angkat Tangan)* |
| :--- | :--- | :--- | :--- | :--- |
| **Deskripsi Gerakan** | Memutar pergelangan tangan bolak-balik (telapak ke atas–bawah) sebanyak **3 siklus cepat** dalam ~1.5–2 detik. | Menggoyangkan pergelangan/tangan ke kanan–kiri atau atas–bawah 3× cepat. | Menggerakkan tangan membentuk pola angka 8 (atau huruf S) di udara. | Mengetuk permukaan/tubuh 2× diikuti mengangkat lengan ke atas. |
| **Signature Sensor GY-87 (MPU6050 + HMC5883L)** | **Sangat Khas di Gyroscope sumbu lengan (`gx`/`gy`)**: osilasi bolak-balik ±200–450 °/s dengan *zero-crossing* teratur (5–6 kali dalam 2 detik) + perubahan vektor gravitasi `ay`/`az` bergantian, sementara akselerasi translasi relatif moderat. | Dominan pada Accelerometer (lonjakan SVM > 2.5g berulang) dan sedikit Gyro. | Pola kontinu multi-sumbu (Accel + Gyro) dengan durasi lebih panjang (~2.5–3 detik). | Dua impuls tajam (spike > 3g) diikuti perubahan sudut pitch > 60°. |
| **Risiko False Alarm (ADL)** | **Sangat Rendah** — jarang sekali aktivitas harian memutar pergelangan ±180° bolak-balik 3× berturut-turut dalam < 2 detik (kecuali memutar obeng sangat cepat, itu pun amplitudo/ritmenya berbeda). | **Sedang–Tinggi** — mirip dengan mengibas tangan basah, menepuk, melambai cepat, mengocok botol, atau berlari. | **Rendah**, tetapi variasi antar-individu sangat tinggi sehingga akurasi klasifikasi klasik turun. | **Sedang** — mudah terpicu saat menaruh barang keras lalu mengangkat tangan; butuh permukaan untuk mengetuk. |
| **Kemudahan saat Ruang Terbatas / Panik** | **Sangat Tinggi** — lengan tidak perlu mengayun lebar, bisa dilakukan sambil duduk, berbaring, atau tangan menempel di meja/tubuh. | **Tinggi**, tetapi butuh ruang gerak lengan lebih luas. | **Rendah** — sulit dilakukan konsisten saat panik atau ruang sempit. | **Sedang** — bergantung pada ketersediaan permukaan untuk mengetuk. |
| **Durasi & Panjang Window** | **1.5–2.0 detik** (pas dengan *window* 2 detik @ 50 Hz). | 1.2–1.8 detik. | 2.5–3.5 detik (butuh *window* lebih besar, menambah latensi & RAM). | 2.0–2.5 detik. |
| **Skor Total (1–5)** | **4.8 / 5.0 (TERPILIH)** | 3.7 / 5.0 (Cadangan) | 3.1 / 5.0 | 3.4 / 5.0 |

---

## 3. Keputusan Final: **Triple Wrist Twist (Pronasi–Supinasi 3× Cepat)**

Divisi AI mengunci **Triple Wrist Twist** sebagai gesture SOS utama dengan alasan teknis:
1. **Pemisahan Sinyal Optimal:** Aktivitas harian seperti berjalan, mengetik, dan makan memiliki energi dominan di accelerometer translasi atau gerakan lambat, sedangkan *Triple Wrist Twist* menciptakan **osilasi kecepatan sudut (*angular velocity*) tinggi yang periodik** pada sumbu rotasi lengan bawah disertai pembalikan tanda gravitasi pada sumbu accelerometer.
2. **Cocok dengan ML Klasik:** Fitur sederhana seperti `gyro_rms`, `gyro_std`, `gyro_peak_to_peak`, `gyro_zcr` (*zero-crossing rate*), `acc_svm_std`, dan rasio energi Gyro/Accel sangat kuat memisahkan *Triple Wrist Twist* dari ADL dengan model **Random Forest** berdimensi kecil.
3. **Aman & Ergonomis:** Tidak memerlukan ayunan lengan besar dan tidak memerlukan permukaan untuk mengetuk.

> **Catatan Cadangan:** Apabila pada saat pengujian *collecting dataset* Minggu 2 ditemukan kendala orientasi pemasangan gelang, **Rapid Triple Shake** disiapkan sebagai kandidat cadangan (*fallback*) tanpa perlu mengubah arsitektur pipeline AI (cukup mengganti dataset training).

---

## 4. Skema Kelas Klasifikasi & Pelabelan

- **Target Klasifikasi Model TinyML (Biner):**
  - `0` = **`Normal`** (seluruh aktivitas harian / ADL + diam)
  - `1` = **`SOS`** (gerakan *Triple Wrist Twist*)
- **Metadata Sub-Aktivitas (`activity_name`) saat Collecting Dataset:**
  Meskipun model dilatih secara biner (`0` vs `1`), setiap file rekaman **wajib** menyimpan label sub-aktivitas spesifik agar Divisi AI dapat mengevaluasi **False Alarm Rate (FAR) per aktivitas**:
  - Kelas `SOS (1)`: `sos_wrist_twist`
  - Kelas `Normal (0)`:
    1. `adl_idle` (diam, duduk, berdiri tenang)
    2. `adl_walking` (berjalan normal & cepat)
    3. `adl_typing` (mengetik keyboard / pakai HP)
    4. `adl_eating` (makan / minum dengan gelas)
    5. `adl_reaching` (mengambil / memindahkan barang di meja)
    6. `adl_waving` (melambai tangan — *hard negative*)
    7. `adl_clapping` (bertepuk tangan / menepuk — *hard negative*)
    8. `adl_writing` (menulis / memutar gagang pintu atau obeng ringan — *hard negative*)

---

## 5. Proteksi Anti-False-Alarm di Level Runtime (Post-Processing)

Selain klasifikasi per-window oleh Random Forest, pada ESP32-S3 diterapkan **2 lapis pengaman tambahan**:
1. **Confidence Threshold:** Prediksi dianggap `SOS` hanya jika probabilitas/voting Random Forest $P(\text{SOS}) \ge 0.65$ (dapat dituning dari kurva Precision-Recall).
2. **Cooldown Timer:** Setelah satu event `SOS` terkirim ke MQTT, sistem menerapkan *cooldown* (mis. **10 detik**) agar tidak terjadi *spam* notifikasi berulang untuk satu insiden yang sama.
