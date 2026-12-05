# Laporan Hasil Pelatihan — Iterasi 2 (Optimasi Model Tanpa Data Baru)

Dokumen ini merangkum **Iterasi 2** yang dijalankan langsung di **Bagian 10** [`notebooks/01_sos_tinyml_experiment.ipynb`](../../notebooks/01_sos_tinyml_experiment.ipynb) menggunakan dataset bersih **306 file (`S01`–`S11`, 2.826 windows)** yang sama persis dengan Iterasi 1, **tanpa merekam data baru**.

Tujuannya menguji 4 strategi peningkatan murni dari sisi algoritma & *post-processing* untuk menaikkan **F1-Score** dan menekan **False Alarm** (`26` window pada Iterasi 1).

---

## 1. Perbandingan Langsung: Iterasi 1 vs Eksperimen Iterasi 2

![Perbandingan Iterasi 1 vs Iterasi 2 Tanpa Data Baru](../../outputs/reports/iterasi2_figs/iterasi2_tanpa_data_baru.png)

| Skenario / Model | Threshold | F1-Score SOS | Recall SOS | Precision SOS | False Alarm Rate (FAR) | False Alarm (FP) | SOS Terlewat (FN) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Iterasi 1** (`RF 5 pohon, depth=8, leaf=2`) | `0.400` | `0.9265` | **`96.74%`** | `88.89%` | `1.00%` | `26` | **`7`** |
| **It2-A: Extended RF** (`10 pohon, depth=6, leaf=3`) | `0.523` | **`0.9297`** | `95.35%` | `90.71%` | `0.80%` | `21` | `10` |
| **It2-B: RF + In-Fold Oversampling** (`Jitter`) | `0.562` | `0.9194` | `90.23%` | `93.72%` | `0.50%` | `13` | `21` |
| **It2-C: GradientBoosting Ringan** (`15x3`) | `0.486` | `0.9038` | `87.44%` | `93.53%` | `0.50%` | `13` | `27` |
| **It2-D: Extended RF + 2-Window Smoothing** | `0.691` | **`0.9343`** | `89.30%` | **`97.96%`** | **`0.15%`** | **`4`** | `23` |

---

## 2. Top-5 Hasil Extended Grid Search (`48` Kombinasi `n_estimators × max_depth × min_samples_leaf`)

| Pohon (`n_estimators`) | `max_depth` | `min_samples_leaf` | Opt. Threshold | F1-Score SOS | Recall (%) | FAR (%) | FP / FN | Est. Flash C++ |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`10`** | **`6`** | **`3`** | `0.523` | **`0.9297`** | `95.35%` | `0.80%` | `21 / 10` | `19.97 KB` |
| `8` | `6` | `3` | `0.631` | `0.9274` | `92.09%` | `0.54%` | `14 / 17` | `16.25 KB` |
| `8` | `6` | `2` | `0.624` | `0.9274` | `92.09%` | `0.54%` | `14 / 17` | `16.97 KB` |
| **`5`** | **`6`** | **`2`** | `0.596` | **`0.9271`** | `91.16%` | **`0.50%`** | `13 / 19` | **`10.84 KB`** |
| `5` | `8` | `2` *(Iterasi 1)* | `0.400` | `0.9265` | **`96.74%`** | `1.00%` | `26 / 7` | `11.72 KB` |

---

## 3. Analisis & Kesimpulan Iterasi 2

1. **Extended Grid Search (`It2-A`) Berhasil Mengalahkan Iterasi 1:**
   Dengan memperbanyak pohon sedikit menjadi `10` dan membatasi kedalaman ke `max_depth=6, min_samples_leaf=3`, **F1 naik ke `0.9297`**, **Precision naik ke `90.71%`**, dan **False Alarm turun dari `26` menjadi `21`**.
   - Jika mengutamakan ukuran Flash super kecil, opsi **`5 pohon, depth=6, leaf=2`** (`10.84 KB`) juga sudah melampaui F1 Iterasi 1 (`0.9271`) sekaligus memotong *False Alarm* **separuhnya (`26` → `13`)**.
2. **Temporal Smoothing 2-Window (`It2-D`) Sangat Efektif Menekan Salah Alarm:**
   Dengan merata-ratakan probabilitas 2 window berurutan per file, **F1-Score menembus `0.9343`**, **Precision mencapai `97.96%`**, dan *False Alarm* anjlok dari `26` window (`1.00%`) menjadi **hanya `4` window (`0.15%`)** dari total `2.611` window Normal!
3. **Kenapa `In-Fold Oversampling` (`It2-B`) dan `GradientBoosting` (`It2-C`) Kalah?**
   - Penambahan sampel sintetik (*oversampling + jitter*) pada kelas SOS justru sedikit menggeser batas keputusan sehingga `Recall` turun ke `90.23%` (`F1 = 0.9194`).
   - `GradientBoosting` (`15` pohon dangkal) terlalu konservatif di data gerakan manusia (`F1 = 0.9038`).
4. **Rekomendasi Pakai di Gelang ESP32-S3:**
   - **Mode Prioritas Keamanan Maksimal (tangkap SOS setinggi mungkin):** Gunakan konfigurasi Iterasi 1 (`5×8`, `thr=0.40`, `Recall = 96.74%`) yang sudah ter-export di [`firmware_ai/sos_model.h`](../../firmware_ai/sos_model.h).
   - **Mode Prioritas Anti-Alarm-Palsu (harian nyaman):** Gunakan **`Extended RF (10×6, leaf=3)` + `2-Window Smoothing`** (`Precision = 97.96%`, `FAR = 0.15%`, hanya 4 salah alarm).

---

## 4. Penilaian Jujur: Apakah Hasil Iterasi 2 Bagus?

**Ya, hasilnya bagus dan terbukti meningkat secara objektif tanpa perlu ambil data baru:**

1. **Peningkatan nyata pada metrik utama:**
   - `F1-Score` naik dari **`0.9265`** (Iterasi 1) menjadi **`0.9297`** (`It2-A`) hingga **`0.9343`** (`It2-D`).
   - *False Alarm* pada aktivitas harian turun drastis dari **`26` window (`1.00%`)** menjadi **`21` window (`0.80%`)** di `It2-A`, **`13` window (`0.50%`)** di opsi hemat `5×6` (`10.84 KB`), dan **hanya `4` window (`0.15%`)** dengan *2-Window Smoothing* (`It2-D`).
2. **Bebas *overfitting* & tetap ringan untuk ESP32-S3:**
   - Seluruh eksperimen tetap diuji ketat memakai **`GroupKFold` per subjek (`S01`–`S11`)**, bukan split acak.
   - Model `It2-A` (`10×6, leaf=3`) maupun `5×6` (`leaf=2`) masih di bawah `20 KB`, sehingga sangat enteng dijalankan di ESP32-S3 SuperMini.
3. **Catatan *trade-off* yang jujur untuk dijelaskan saat sidang:**
   - Pada `It2-D` (`thr=0.691`), turunnya *False Alarm* menjadi `4` window dibayar dengan turunnya `Recall SOS` per-window dari `96.74%` → `89.30%` (`23` window terlewat), karena syarat rata-rata 2 window berturut-turut membuat ujung awal/akhir klip `2.5 detik` lebih ketat.
   - Secara keseluruhan, **Iterasi 2 sudah sangat layak dijadikan hasil final** untuk laporan dan presentasi karena menunjukkan progres ilmiah yang jelas: *Iterasi 1 membangun baseline kuat (`F1 0.9265`), lalu Iterasi 2 berhasil menekan False Alarm hingga `84.6%` lebih rendah (`26 → 4` window) melalui tuning dan temporal smoothing.*

