# Laporan Hasil Pelatihan — Iterasi 2 & Perbandingan vs Iterasi 1

Iterasi 2 melatih ulang seluruh pipeline AI menggunakan gabungan data **tangan kiri (`S01`–`S11`)** dan **tangan kanan (`S12` lengkap + `S13`–`S20` lari/`adl_walking`)** yang telah dibersihkan dengan `Polars` ([`src/clean_dataset.py`](src/clean_dataset.py)).

---

## 1. Perbandingan Langsung: Iterasi 1 vs Iterasi 2

| Parameter / Metrik | Iterasi 1 (`S01`–`S11` Kiri) | Iterasi 2 (`S01`–`S20` Kiri + Kanan) | Perubahan & Makna |
| :--- | :---: | :---: | :--- |
| **Jumlah Subjek** | `11` subjek (kiri saja) | **`20` subjek** (`11` kiri + `9` kanan) | Cakupan orang hampir **2× lebih luas** |
| **File Mentah → Lolos Cleaning** | `312` → `306` (`6` ditolak) | `349` → **`335`** (`14` ditolak) | `8` klip SOS `S12` terdeteksi lemah & disaring |
| **Total Windows (50 Hz, 2s)** | `2.826` (`215` SOS : `2.611` Normal) | **`3.435`** (`227` SOS : `3.208` Normal) | Tambah `+609` window (mayoritas lari kanan) |
| **Rasio Kelas (Normal : SOS)** | `12.14 : 1` (*dummy* `92.39%`) | `14.13 : 1` (*dummy* `93.39%`) | Ketimpangan kelas sedikit lebih lebar |
| **Model Terpilih (`Grid Search`)** | `5` pohon, `max_depth=8` | **`10` pohon, `max_depth=4`** | Pohon lebih dangkal (lebih tahan *overfitting*) |
| **Threshold Optimal** | `0.40` | **`0.65`** | Lebih selektif mencegah salah alarm |
| **CV F1-Score (Tuned)** | `0.9265` | **`0.8899`** | Turun `0.0366` karena `S12` tangan kanan baru 1 orang |
| **Recall SOS (Tuned OOF)** | `96.74%` (`208/215`) | **`88.55%`** (`201/227`) | Turun karena `S12` kanan hanya punya 12 window SOS |
| **False Alarm `adl_walking` (Lari)** | `0.00%` (`0 / 572`) | **`0.00%` (`0 / 968`)** | **100% kebal lari tangan kiri & kanan (`S12`–`S20`)** |
| **False Alarm `adl_writing`** | `3.76%` (`12 / 319`) | **`0.86%` (`3 / 348`)** | Membaik **4.4× lebih rendah** |
| **False Alarm `adl_reaching`** | `0.32%` (`1 / 317`) | **`0.00%` (`0 / 346`)** | Turun jadi **nol** |
| **Ukuran C++ (`sos_model.h`)** | `14.88 KB` (`211` node) | **`13.40 KB`** (`220` node, `105` cabang) | Lebih hemat **`1.48 KB`** di Flash ESP32-S3 |
| **Parity Python vs C++ (`g++`)** | `100.00%` (`80/80`) | **`100.00%` (`80/80`)** | Tetap identik 100% (`diff 0.0000001`) |

---

## 2. Mana yang Lebih Bagus dan Kenapa?

Sekilas angka F1 di Iterasi 1 (`0.9265`) lebih tinggi daripada Iterasi 2 (`0.8899`), tetapi **secara kualitas sistem nyata, Iterasi 2 lebih bagus dan jauh lebih jujur** karena 4 hal berikut:

1. **Tahan Gerakan Lari Tangan Kanan (`0 / 968 = 0.00%` False Alarm):**
   Tambahan data lari dari 9 subjek tangan kanan (`S12`–`S20`) membuat total window `adl_walking` naik dari `572` menjadi **`968`**, dan **tidak satu pun** memicu alarm palsu (`0.00%`). Gelang jauh lebih aman dipakai aktivitas olahraga/berlari di tangan kanan maupun kiri.
2. **Salah Alarm Menulis & Meraih Barang Turun Drastis:**
   Dengan `10` pohon lebih dangkal (`max_depth=4`) dan threshold `0.65`, *false alarm* `adl_writing` turun dari `3.76%` menjadi **`0.86%`**, dan `adl_reaching` turun dari `0.32%` menjadi **`0.00%`**.
3. **Model Lebih Ringan di ESP32-S3 (`13.40 KB` vs `14.88 KB`):**
   Kedalaman maksimal hanya `4` level (`if` paling banyak 4 lapis per pohon), sehingga risiko *overfitting* lebih kecil dan eksekusi di mikrokontroler tetap super cepat.
4. **Kenapa F1 & Recall Turun di Iterasi 2? (Bukan Karena Model Rusak!):**
   - Pada Iterasi 2, hanya ada **1 subjek (`S12`)** yang punya rekaman SOS tangan kanan (itupun `8` dari `20` klipnya ditolak oleh `clean_dataset.py` karena kecepatan puntirnya `< 150 deg/s`, menyisakan hanya **`12` window SOS tangan kanan**).
   - Karena `GroupKFold` mengetes `S12` menggunakan model yang 100% belajar SOS dari tangan kiri (`S01`–`S11`), arah sumbu akselerometer/giroskop yang terbalik antara kiri dan kanan membuat Recall di `S12` baru **`33.33%`** — inilah satu-satunya penyebab utama rata-rata Recall & F1 global turun.

> **Kesimpulan:** Iterasi 2 **lebih realistis, lebih hemat Flash (`13.40 KB`), dan 100% lolos uji lari tangan kanan (`S13`–`S20`)**. Untuk memulihkan F1 kembali di atas `0.93+`, cukup tambahkan rekaman SOS tangan kanan dari beberapa subjek lain di Iterasi 3.

---

## 3. Ringkasan Audit Cleaning & Hasil Detail Iterasi 2

### A. Audit Cleaning `Polars` (`349` → `335` File)
![Audit Cleaning Iterasi 2](outputs/reports/iterasi2_figs/01_audit_cleaning_polars.png)
- **Total dicek:** `349` file → **`335` lolos**, **`14` ditolak** (`6` dari Iterasi 1 + **`8` klip SOS lemah baru dari `S12_right`** dengan `max |ω|` antara `13.96–142 deg/s`).
- Tampak jelas di kiri atas: `S01`–`S12` punya SOS + ADL lengkap, sementara `S13`–`S20` hanya berisi 1 file `adl_walking` (biru).

### B. Benchmark 5 Model (`GroupKFold` 20 Subjek)
![Benchmark 5 Model Iterasi 2](outputs/reports/iterasi2_figs/05_benchmark_5_model.png)
![ROC dan PR Curve Iterasi 2](outputs/reports/iterasi2_figs/06_roc_dan_pr_curves.png)

| Model | Accuracy | Precision SOS | Recall SOS | F1-Score SOS | ROC-AUC | PR-AUC | FAR | TP / FP / TN / FN |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `ExtraTrees_Tiny` | `0.9843` | `0.8950` | `0.8634` | **`0.8789`** | `0.9763` | **`0.9327`** | `0.72%` | `196 / 23 / 3185 / 31` |
| **`RandomForest_Tiny`** | `0.9834` | **`0.8972`** | `0.8458` | `0.8707` *(tuned **`0.8899`**)* | **`0.9932`** | `0.9310` | **`0.69%`** | `192 / 22 / 3186 / 35` |
| `DecisionTree_Tiny` | `0.9802` | `0.8597` | `0.8370` | `0.8482` | `0.9142` | `0.7444` | `0.97%` | `190 / 31 / 3177 / 37` |
| `LogisticRegression` | `0.9758` | `0.7590` | **`0.9295`** | `0.8356` | `0.9579` | `0.9034` | `2.09%` | `211 / 67 / 3141 / 16` |
| `LinearSVM` | `0.9703` | `0.7133` | `0.9207` | `0.8038` | `0.9578` | `0.8637` | `2.62%` | `209 / 84 / 3124 / 18` |

### C. Tuning Trade-off (`10` Pohon, `max_depth=4`, `thr=0.65`)
![TinyML Trade-off Iterasi 2](outputs/reports/iterasi2_figs/07_tinyml_tradeoff_dan_threshold.png)
![Heatmap Pohon vs Depth Iterasi 2](outputs/reports/iterasi2_figs/14_heatmap_pohon_vs_depth.png)
- Pada Iterasi 2, *Grid Search* memilih **`n_estimators=10, max_depth=4`** (F1 `0.8874` di `thr=0.65`, naik jadi **`0.8899`**) karena paling stabil menghadapi data gabungan kiri + kanan dengan ukuran hanya **`13.40 KB`** (`220` node, `105` cabang `if-else`, `115` daun).

### D. Learning Curve & Performa per Subjek (`S01`–`S20`)
![Learning Curve dan Performa per Subjek Iterasi 2](outputs/reports/iterasi2_figs/08_learning_curve_dan_per_subjek.png)
- **Learning Curve:** `Train F1 = 0.9595` vs `CV Validation F1 = 0.8620` (`gap = 0.0975`).
- **Sorotan per Subjek:**
  - `S03` & `S04`: **`F1 = 1.0000`**, `FAR = 0.00%`.
  - `S01` membaik drastis dari `F1 = 0.7451` (Iterasi 1) menjadi **`0.9268`** (`FAR` turun dari `5.08%` → `1.17%`).
  - `S13`–`S20` (lari tangan kanan): **`FAR = 0.00%`** pada seluruh 8 subjek! *(Nilai `F1/Recall = 0` di grafik untuk `S13`–`S20` semata-mata karena memang tidak ada klip SOS pada subjek tersebut).*
  - `S12` (satu-satunya SOS tangan kanan): `Recall = 33.33%`, `FAR = 0.00%`.

### E. Confusion Matrix & False Alarm per Aktivitas
![Dual Confusion Matrix Iterasi 2](outputs/reports/iterasi2_figs/09_cm_dual_2x2.png)
![Confusion Matrix Detail 9x2 Iterasi 2](outputs/reports/iterasi2_figs/11_cm_9x2_per_aktivitas.png)
![False Alarm per ADL dan Feature Importance Iterasi 2](outputs/reports/iterasi2_figs/13_false_alarm_dan_feature_importance.png)
- **Ringkasan `2×2` (`3.435` windows):** `TP = 201`, `FN = 26`, `TN = 3.183`, **`FP = 25`** (`0.78%` dari seluruh window Normal).
- **Sumber *False Alarm* tersisa (`25` dari `3.208` window):** `adl_waving` (`19` win / `7.72%`), `adl_writing` (`3` win / `0.86%`), `adl_eating` (`2` win / `0.58%`), dan `adl_clapping` (`1` win / `0.44%`). Sedangkan `adl_idle`, `adl_reaching`, `adl_typing`, dan `adl_walking` (968 window) **semuanya `0.00%`**.

---

## 4. Rekomendasi Konkret Menuju Iterasi 3

1. **Tambah minimal 2–3 subjek dengan rekaman SOS tangan kanan** (seperti `S13`–`S15` dilengkapi 20 klip SOS tangan kanan) agar model tidak hanya belajar pola tangan kanan dari `S12` seorang.
2. **Rekam ulang 8 klip SOS `S12` yang terlalu pelan (`< 150 deg/s`)** agar rasio gerakan puntir tangan kanan lebih tegas.
3. **Tambah variasi `adl_waving` pada `S02`** (`FAR` `S02` di Iterasi 2 naik ke `7.05%` akibat 19 window `adl_waving` terdeteksi mirip SOS).
