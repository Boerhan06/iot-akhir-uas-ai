# Persiapan & Rencana Kerja — Iterasi 3 (Validasi Lapangan & Penyempurnaan Akhir)

Dokumen ini menjadi panduan persiapan jika tim memutuskan melanjutkan ke **Iterasi 3** setelah hasil **Iterasi 1** (`F1 = 0.9265`, `Recall = 96.74%`) dan **Iterasi 2** (`F1 = 0.9297–0.9343`, `FAR = 0.15%`–`0.80%`).

> **Catatan:** Untuk target demo UAS dengan gelang tangan kiri, **Iterasi 1 + 2 sudah cukup kuat**. Iterasi 3 difokuskan untuk **pembuktian langsung di hardware ESP32-S3 SuperMini** (*live test*) atau penyempurnaan *trade-off* akhir.

---

## 1. Tujuan Utama Iterasi 3

| Jalur | Fokus | Perlu Rekam Data Baru? | Estimasi Waktu |
| :--- | :--- | :---: | :---: |
| **Jalur A (Prioritas Utama)** | Deploy model Iterasi 2 + *2-Window Smoothing* ke ESP32-S3 & **Uji Lapangan (*Live Test*)** | Tidak | 30–45 menit |
| **Jalur B (Opsional Cepat)** | Penyetaraan *threshold* `2-Window Smoothing` (`0.45–0.55`) agar `Recall ≥ 94%` & `FAR < 0.4%` | Tidak | 10–15 menit |
| **Jalur C (Jika Wajib Kanan)** | Tambah dataset tangan kanan (`3–4` subjek lengkap SOS + ADL) untuk model multi-tangan | **Ya** | 1–2 jam |

---

## 2. Jalur A — Deploy & Uji Lapangan di Gelang Fisik ESP32-S3 *(Direkomendasikan)*

### Langkah 1: Pastikan Model & Header C++ Sinkron
Pilih salah satu konfigurasi pemenang Iterasi 2 untuk di-export ke [`firmware_ai/sos_model.h`](../../firmware_ai/sos_model.h):
- **Prioritas Seimbang (`It2-A`):** `RandomForestClassifier(n_estimators=10, max_depth=6, min_samples_leaf=3)` dengan `threshold = 0.523` (`F1 = 0.9297`, `Recall = 95.35%`, `FAR = 0.80%`).
- **Prioritas Super Ringan:** `RandomForestClassifier(n_estimators=5, max_depth=6, min_samples_leaf=2)` dengan `threshold = 0.596` (`F1 = 0.9271`, `FAR = 0.50%`, ukuran `~10.84 KB`).

Verifikasi 100% parity Python vs C++ (`g++`) sebelum flash:
```powershell
npm run ai:verify
```

### Langkah 2: Aktifkan Logika *2-Window Smoothing* di Firmware
Pada [`firmware_ai/esp32_s3_sos_inference.ino`](../../firmware_ai/esp32_s3_sos_inference.ino):
- Simpan probabilitas window sebelumnya (`prev_prob`) dan hitung `avg_prob = (prev_prob + curr_prob) * 0.5f`.
- Gunakan `avg_prob >= threshold` untuk memicu status SOS, lalu terapkan `SOS_COOLDOWN_MS = 10000` (10 detik) agar tidak mengirim spam ke Firebase RTDB.

### Langkah 3: Template Pengujian *Live* di Pergelangan Tangan
Gunakan tabel ini untuk mencatat hasil uji nyata saat sidang/laporan:

| Skenario Uji Lapangan | Target Uji | Berhasil / Terpicu | Catatan (Latency / BPM / Firebase) |
| :--- | :---: | :---: | :--- |
| **1. Gerakan SOS (`Triple Wrist Twist`)** | 10× percobaan | `... / 10` | Target `≥ 9 / 10` terdeteksi |
| **2. Jalan Kaki / Lari Ringan (`2 menit`)** | 0 alarm palsu | `...` kali salah bunyi | Target `0` false alarm |
| **3. Mengetik Laptop / HP (`2 menit`)** | 0 alarm palsu | `...` kali salah bunyi | Target `0` false alarm |
| **4. Melambai & Menulis (`2 menit`)** | ≤ 1 alarm palsu | `...` kali salah bunyi | Uji skenario paling mirip SOS |
| **5. Waktu Inferensi & Kirim Firebase** | `< 20 ms` inferensi | `... ms` | Cek status `CRITICAL`/`HIGH` di RTDB |

---

## 3. Jalur B — Penyetaraan *Threshold* `It2-D` (Tanpa Data Baru)

Di Iterasi 2, `It2-D` (*2-Window Smoothing* pada `thr = 0.691`) menghasilkan **FAR sangat rendah (`0.15%`, hanya 4 salah alarm)** namun `Recall` turun ke `89.30%`.

Pada Iterasi 3 (Jalur B), lakukan penyapuan *threshold* khusus di rentang **`0.45` s/d `0.58`** pada kurva *2-Window Smoothing* di notebook untuk mencari titik tengah terbaik:
- **Target metrik:** `Recall SOS ≥ 94%` dan `FAR ≤ 0.40%` (`FP ≤ 10` window).

---

## 4. Jalur C — Ekspansi Multi-Tangan (Hanya Jika Wajib Mendukung Tangan Kanan)

Berdasarkan pembelajaran dari percobaan sebelumnya (saat hanya ada 1 subjek SOS tangan kanan `S12`), **jangan memasukkan data tangan kanan hanya 1 subjek atau hanya 1 aktivitas saja**. Jika ingin mendukung tangan kiri & kanan sekaligus:

1. **Kuota Minimal Data Baru:** Rekam minimal **3–4 subjek lengkap** (`S12`–`S15`) di **tangan kanan**, masing-masing berisi `20` klip `sos_wrist_twist` + seluruh `8` aktivitas ADL.
2. **Cleaning Ketat:** Jalankan `npm run data:clean` dan pastikan semua klip SOS tangan kanan punya `max |ω| >= 150 deg/s` (rekam ulang bila ada yang ditolak).
3. **Training & Evaluasi Terpisah:** Jalankan [`notebooks/01_sos_tinyml_experiment.ipynb`](../../notebooks/01_sos_tinyml_experiment.ipynb) dan cek skor `Out-of-Fold` per subjek khusus pada grup `right` vs `left` untuk memastikan keduanya sama-sama di atas `F1 ≥ 0.90`.

---

## 5. Checklist Kesiapan Akhir Sebelum Presentasi / Sidang

- [ ] [`firmware_ai/sos_model.h`](../../firmware_ai/sos_model.h) sudah ter-flash ke **ESP32-S3 SuperMini**.
- [ ] Hasil uji `npm run ai:verify` berstatus **100.00% (`80/80`)**.
- [ ] Koneksi **Firebase RTDB** (`npm run firebase:test` & `npm run firebase:read`) teruji aktif.
- [ ] Laporan hasil uji lapangan (tabel di Bagian 2) terisi untuk ditampilkan saat demo.
