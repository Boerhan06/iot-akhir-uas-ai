# Laporan Hasil Pelatihan — Iterasi 1 (Dataset Asli 11 Subjek `S01`–`S11`)

Dokumen ini merangkum seluruh hasil pembersihan data (*cleaning*), pelatihan model, evaluasi metrik, dan **panduan lengkap makna serta cara membaca setiap gambar grafik** (beserta gambarnya langsung) yang dihasilkan di [`notebooks/01_sos_tinyml_experiment.ipynb`](../../notebooks/01_sos_tinyml_experiment.ipynb).

---

## 1. Ringkasan Eksekutif Iterasi 1

| Komponen | Hasil Iterasi 1 (Terverifikasi) | File / Referensi |
| :--- | :--- | :--- |
| **Sumber Data** | **100% Data Rekaman Asli** (`S01`–`S11`, 50 Hz GY-87) | `data/cleaned/` |
| **Hasil Cleaning (`Polars`)** | **312 file** dicek → **306 lolos**, **6 ditolak** (`sos_too_weak`) | [`outputs/reports/cleaning_report.csv`](../../outputs/reports/cleaning_report.csv) |
| **Total Sliding Window** | **2.826 windows** (`215` SOS, `2.611` Normal, rasio `12.14 : 1`) | `data/processed/features.csv` |
| **Model Terpilih (Tuned)** | **`RandomForest_Tiny`** (`n_estimators=5`, `max_depth=8`) | [`outputs/models/random_forest_tiny.joblib`](../../outputs/models/random_forest_tiny.joblib) |
| **Threshold Optimal** | **`0.40`** (hasil optimasi Precision-Recall) | [`outputs/models/training_metadata.json`](../../outputs/models/training_metadata.json) |
| **CV F1-Score (Tuned)** | **`0.9265`** (sebelum tuning `0.9095`) | `training_metadata.json` |
| **Recall SOS (Tuned OOF)** | **`96.74%`** (`208 / 215` window SOS terdeteksi) | [`outputs/reports/false_alarm_by_adl.csv`](../../outputs/reports/false_alarm_by_adl.csv) |
| **Struktur & Ukuran C++** | **`14.88 KB`** (`5` pohon, `211` node, `103` cabang `if-else`, `108` daun) | [`firmware_ai/sos_model.h`](../../firmware_ai/sos_model.h) |
| **Parity Python vs C++ (`g++`)** | **`100.00%` (`80 / 80`)**, selisih probabilitas maks `0.0000000` | [`src/verify_cpp_parity.py`](../../src/verify_cpp_parity.py) |

---

## 2. Hasil Cleaning Dataset (`Polars`)

Dari **312 file CSV** mentah di `data/raw/` (11 subjek `S01`–`S11`), script [`src/clean_dataset.py`](../../src/clean_dataset.py) meloloskan **306 file** ke `data/cleaned/` dan menolak **6 file** karena puncak kecepatan sudutnya (`max |ω|`) di bawah ambang `150 deg/s` (klip SOS telat digerakkan atau hampir diam):

| File Ditolak | Subjek | Baris Raw → Clean | `max \|ω\|` (`deg/s`) | Alasan |
| :--- | :---: | :---: | :---: | :--- |
| `S01_left_sos_wrist_twist_20261202_160348.csv` | `S01` | 125 → 125 | `20.37` | `sos_too_weak (< 150.0)` |
| `S06_left_sos_wrist_twist_20261202_171746.csv` | `S06` | 125 → 125 | `9.03` | `sos_too_weak (< 150.0)` |
| `S06_left_sos_wrist_twist_20261202_171800.csv` | `S06` | 125 → 125 | `14.38` | `sos_too_weak (< 150.0)` |
| `S11_left_sos_wrist_twist_20261203_022521.csv` | `S11` | 125 → 125 | `135.35` | `sos_too_weak (< 150.0)` |
| `S11_left_sos_wrist_twist_20261203_022532.csv` | `S11` | 125 → 125 | `5.12` | `sos_too_weak (< 150.0)` |
| `S11_left_sos_wrist_twist_20261203_022537.csv` | `S11` | 125 → 125 | `42.55` | `sos_too_weak (< 150.0)` |

---

## 3. Penjelasan Lengkap Setiap Gambar Grafik (Makna & Cara Membacanya)

### Bagian 1 — Audit Cleaning Dataset IMU (`Polars`)

![Audit Cleaning Dataset Polars](../../outputs/reports/iterasi1_figs/01_audit_cleaning_polars.png)

1. **Kiri Atas — Distribusi File Lolos per Subjek (`SOS vs ADL`):**
   - **Makna:** Menunjukkan proporsi file SOS (merah) dan ADL Normal (biru) untuk masing-masing subjek `S01`–`S11`.
   - **Cara baca:** Semua subjek punya batang biru (`8` aktivitas ADL) dan batang merah (`~17–20` klip SOS) yang relatif seimbang agar model tidak berat sebelah ke satu orang saja.
2. **Kanan Atas — Total Sampel Bersih per Aktivitas:**
   - **Makna:** Total baris 50 Hz yang tersisa setelah cleaning untuk ke-9 aktivitas.
   - **Cara baca:** Bar merah (`sos_wrist_twist`) lebih pendek daripada `adl_walking` (30–45 detik), karena durasi 1 klip SOS hanya `2.5 detik`. Itu sebabnya rasio window menjadi `12.14 : 1`.
3. **Kiri Bawah — Audit Puncak Kecepatan Sudut `|ω|` pada Klip SOS:**
   - **Makna:** Memisahkan klip SOS yang gerakannya tegas (hijau, di kanan garis putus-putus `150 deg/s`) dari klip SOS yang gagal/telat gerak (merah, di kiri garis `150 deg/s`).
   - **Cara baca:** Semakin ke kanan posisi batang hijau, semakin cepat gerakan puntiran pergelangan tangan subjek. Klip di sebelah kiri garis `150 deg/s` (6 file) otomatis ditolak saat cleaning.
4. **Kanan Bawah — Kualitas Sinyal (`Estimasi Hz vs Jumlah Gap > 60 ms`):**
   - **Makna:** Mengukur kestabilan pengiriman data 50 Hz dari ESP32-S3 lewat USB/Wi-Fi.
   - **Cara baca:** Titik-titik yang menumpuk tepat di garis vertikal hijau **`50.0 Hz`** dan nilai Y mendekati **`0`** berarti rekaman sangat stabil tanpa paket yang hilang.

---

### Bagian 2 — Sinyal Mentah 6-Axis GY-87 + Kecepatan Sudut Total `|ω|`

![Sinyal 6-Axis GY-87 dan Kecepatan Sudut Total](../../outputs/reports/iterasi1_figs/02_sinyal_gy87_dan_omega.png)

Grid 4 baris × 3 kolom membandingkan `sos_wrist_twist` melawan 3 aktivitas jebakan (*hard-negative*: `adl_writing`, `adl_waving`, `adl_clapping`):
- **Kolom 1 — Accelerometer (`ax, ay, az` dalam `g`):** Menunjukkan perubahan gravitasi dan hentakan linear.
- **Kolom 2 — Gyroscope 3-Sumbu (`gx, gy, gz` dalam `deg/s`):** Pada `sos_wrist_twist` (baris atas), tampak **puncak bolak-balik tajam** (positif–negatif bergantian cepat) akibat gerakan pronasi–supinasi pergelangan tangan.
- **Kolom 3 — Kecepatan Sudut Total `|ω| = sqrt(gx² + gy² + gz²)`:**
  - **Cara baca:** Lihat garis putus-putus oranye di **`250 deg/s`**. Gerakan SOS (merah) menembus jauh di atas garis `250 deg/s` berulang kali, sedangkan `adl_writing` atau `adl_waving` (biru) cenderung lebih rendah atau tidak seperiodik SOS.

---

### Bagian 3 — Distribusi 4 Fitur Kunci, Boxplot Outlier (IQR), & Proyeksi PCA 2D

![Distribusi 4 Fitur Kunci dan Boxplot IQR Outlier](../../outputs/reports/iterasi1_figs/03_distribusi_fitur_dan_iqr_outlier.png)

1. **Histogram (Baris Atas) & Boxplot Outlier IQR (Baris Bawah):**
   - **Makna:** Membandingkan 4 fitur giroskop terkuat (`gx_rms`, `gx_ptp`, `gyro_svm_rms`, `gyro_to_acc_energy_ratio`) antara kelas Normal (abu-abu) vs SOS (merah).
   - **Cara baca:**
     - Pada **Histogram**, semakin terpisah puncak abu-abu (kiri) dan merah (kanan), semakin mudah AI membedakan SOS dari aktivitas biasa.
     - Pada **Boxplot**, kotak adalah rentang 25%–75% data (*IQR*), garis tengah adalah median, dan titik-titik di luar kumis (*whisker*) adalah **outlier alami** (saat subjek memuntir lebih kencang/pelan dari rata-rata).

![Proyeksi PCA 2D 38 Fitur IMU](../../outputs/reports/iterasi1_figs/04_pca_2d_klaster.png)

2. **Visualisasi PCA 2D (38 Fitur IMU):**
   - **Makna:** Memadatkan 38 fitur menjadi 2 sumbu (`PC1` dan `PC2`) untuk melihat peta klaster seluruh 2.826 window.
   - **Cara baca:** Bintang merah (`sos_wrist_twist`) berkumpul terpisah di area kanan/atas dari titik-titik ADL, sementara titik ADL yang paling dekat dengan area bintang merah (seperti `adl_waving` / `adl_writing`) adalah kandidat *false alarm* paling tinggi.

---

### Bagian 4 — Benchmark 5 Model ML Klasik (`GroupKFold` per Subjek)

![Perbandingan Performa 5 Model ML](../../outputs/reports/iterasi1_figs/05_benchmark_5_model.png)

![ROC Curve dan Precision-Recall Curve](../../outputs/reports/iterasi1_figs/06_roc_dan_pr_curves.png)

Hasil lengkap dari [`outputs/reports/benchmark_summary.csv`](../../outputs/reports/benchmark_summary.csv):

| Model | Accuracy | Precision SOS | Recall SOS | F1-Score SOS | ROC-AUC | PR-AUC | False Alarm Rate | TP / FP / TN / FN |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`RandomForest_Tiny`** | `0.9866` | `0.9317` | `0.8884` | **`0.9095`** | `0.9905` | **`0.9595`** | **`0.54%`** | `191 / 14 / 2597 / 24` |
| `LogisticRegression` | `0.9844` | `0.8519` | `0.9628` | `0.9039` | `0.9907` | `0.9583` | `1.38%` | `207 / 36 / 2575 / 8` |
| `ExtraTrees_Tiny` | `0.9823` | `0.8947` | `0.8698` | `0.8821` | `0.9944` | `0.9506` | `0.84%` | `187 / 22 / 2589 / 28` |
| `LinearSVM` | `0.9752` | `0.7935` | `0.9116` | `0.8485` | `0.9868` | `0.9285` | `1.95%` | `196 / 51 / 2560 / 19` |
| `DecisionTree_Tiny` | `0.9745` | `0.8593` | `0.7953` | `0.8261` | `0.8924` | `0.7014` | `1.07%` | `171 / 28 / 2583 / 44` |

- **Cara baca Grouped Bar Chart:** Batang biru (F1), hijau (Recall), dan kuning (Precision) menunjukkan `RandomForest_Tiny` paling seimbang dan tertinggi F1-nya (`0.9095`).
- **Cara baca ROC & Precision-Recall (PR) Curve:**
  - **ROC Curve (Kiri):** Semakin menempel ke **pojok kiri atas** (`AUC` mendekati `1.0`), semakin bagus pemisahan kelas.
  - **PR Curve (Kanan):** Karena data timpang (`12.14 : 1`), **PR Curve lebih jujur**. Kurva yang menempel ke **pojok kanan atas** (`AP = 0.9595` pada `RandomForest_Tiny`) berarti Recall tinggi tetap bisa dicapai tanpa memicu banyak alarm palsu.

---

### Bagian 5 — TinyML Trade-off & Optimasi Threshold Probabilitas

![TinyML Trade-off dan Optimasi Threshold](../../outputs/reports/iterasi1_figs/07_tinyml_tradeoff_dan_threshold.png)

1. **Kiri — F1-Score vs Ukuran Flash ESP32-S3 (`KB`):**
   - **Makna:** Memplot performa F1 terhadap estimasi ukuran kode C++ (`n_estimators` = `5, 10, 15, 20, 30` × `max_depth` = `4, 6, 8`).
   - **Cara baca:** Titik paling atas dan tetap berada di sisi kiri (ukuran kecil) adalah pemenang paling efisien: **`5` pohon, `max_depth=8`** (`F1 = 0.9209` sebelum threshold tuning).
2. **Kanan — Optimasi Threshold Probabilitas `P(SOS)`:**
   - **Cara baca:** Garis vertikal hitam di **`thr = 0.40`** adalah titik puncak **F1-Score (`0.9265`)**, di mana **Recall SOS melonjak ke `96.74%`** sementara *False Alarm Rate* tetap rendah (`~1.00%`).

---

### Bagian 6 — Learning Curve & Generalisasi per Subjek (`S01`–`S11`)

![Learning Curve dan Performa per Subjek](../../outputs/reports/iterasi1_figs/08_learning_curve_dan_per_subjek.png)

1. **Learning Curve (Kiri):**
   - **Makna:** Menguji apakah model *overfitting* (menghafal data latih) atau kurang data (*underfitting*).
   - **Cara baca:** **`Train F1 = 0.9747`** dan **`CV Validation F1 = 0.9045`** (selisih/gap **`0.0702` ≈ 7%**). Keduanya tinggi dan relatif dekat, artinya model **sehat dan tidak overfitting ekstrem**.
2. **Performa Out-of-Fold per Subjek (Kanan):**
   - **Cara baca:** Menunjukkan F1 dan Recall pada tiap orang saat orang tersebut dijadikan data uji (*unseen subject*):

| Subjek | Windows | F1-Score SOS | Recall SOS | False Alarm Rate (%) |
| :---: | :---: | :---: | :---: | :---: |
| `S01` | 275 | `0.7451` | `100.00%` | `5.08%` |
| `S02` | 248 | `0.8235` | `100.00%` | `3.96%` |
| `S03` | 247 | `1.0000` | `100.00%` | `0.00%` |
| `S04` | 247 | `0.9756` | `100.00%` | `0.44%` |
| `S05` | 247 | `0.9189` | `85.00%` | `0.00%` |
| `S06` | 245 | `0.9412` | `88.89%` | `0.00%` |
| `S07` | 247 | `0.9524` | `100.00%` | `0.88%` |
| `S08` | 247 | `1.0000` | `100.00%` | `0.00%` |
| `S09` | 290 | `0.9756` | `100.00%` | `0.37%` |
| `S10` | 289 | `1.0000` | `100.00%` | `0.00%` |
| `S11` | 244 | `0.9375` | `88.24%` | `0.00%` |

---

### Bagian 7 — 4 Jenis Confusion Matrix, False Alarm per ADL, & Feature Importance

#### 7A. Dual Confusion Matrix 2×2 (`Tuned RandomForest_Tiny`)
![Dual Confusion Matrix 2x2](../../outputs/reports/iterasi1_figs/09_cm_dual_2x2.png)
- **Cara baca:**
  - **Kiri Atas (`TN`):** Normal benar ditebak Normal (`2.585` window / `99.00%`).
  - **Kanan Atas (`FP` / False Alarm):** Normal salah dikira SOS (`26` window / `1.00%`).
  - **Kiri Bawah (`FN` / Missed SOS):** SOS tidak terdeteksi (`7` window / `3.26%`).
  - **Kanan Bawah (`TP`):** SOS benar terdeteksi (`208` window / `96.74%`).

#### 7B. Perbandingan Confusion Matrix 5 Model Benchmark (`GroupKFold` OOF)
![Perbandingan Confusion Matrix 5 Model](../../outputs/reports/iterasi1_figs/10_cm_5_model_benchmark.png)
- **Cara baca:** Membandingkan langsung kotak `FP` (kanan atas) dan `FN` (kiri bawah) dari kelima model. `RandomForest_Tiny` mencetak `F1` terbaik (`0.910` sebelum threshold tuning) dengan `FP` paling kecil (`14`).

#### 7C. Confusion Matrix Detail per Aktivitas (9×2)
![Confusion Matrix Detail 9x2 per Aktivitas](../../outputs/reports/iterasi1_figs/11_cm_9x2_per_aktivitas.png)
- **Cara baca:** Setiap baris adalah 1 aktivitas nyata; kolom kanan menunjukkan berapa persen & berapa window aktivitas itu yang memicu prediksi SOS. Sumber *false alarm* hanya berasal dari 4 aktivitas (`adl_waving` `4.78%`, `adl_writing` `3.76%`, `adl_eating` `0.94%`, `adl_reaching` `0.32%`), sedangkan `adl_idle`, `adl_walking`, `adl_typing`, dan `adl_clapping` **0.00% salah deteksi**.

#### 7D. Multi-Class Confusion Matrix 9×9 (`GroupKFold`)
![Multi-Class Confusion Matrix 9x9](../../outputs/reports/iterasi1_figs/12_cm_9x9_multiclass.png)
- **Cara baca:** Diagonal utama (kiri atas ke kanan bawah) menunjukkan akurasi pengenalan masing-masing dari ke-9 gerakan. Kotak biru di luar diagonal menunjukkan gerakan apa yang paling mirip satu sama lain (misalnya `adl_writing` vs `adl_typing` atau `adl_eating` vs `adl_reaching`).

#### 7E. Recall SOS vs False Alarm per ADL & Top-15 Feature Importance
![False Alarm per ADL dan Top-15 Feature Importance](../../outputs/reports/iterasi1_figs/13_false_alarm_dan_feature_importance.png)
- **Cara baca:** Panel kiri membandingkan Recall SOS (`96.7%`, merah) vs False Alarm tiap ADL (biru). Panel kanan menunjukkan 15 fitur yang paling menentukan keputusan pohon (`gyro_svm_*`, `gx_*`, `gyro_to_acc_energy_ratio`, dll.).

---

### Bagian 7B — Heatmap Pemilihan Jumlah Pohon & Kedalaman + Diagram Pohon Keputusan

![Heatmap Jumlah Pohon vs Kedalaman Cabang](../../outputs/reports/iterasi1_figs/14_heatmap_pohon_vs_depth.png)

1. **Heatmap `n_estimators` vs `max_depth`:**
   - **Cara baca:** Peta kiri menampilkan CV F1-Score seluruh **15 kombinasi** (`5, 10, 15, 20, 30` pohon × `depth 4, 6, 8`), sedangkan peta kanan menampilkan ukuran C++-nya (`KB`). Kombinasi **`5` pohon & `max_depth=8`** meraih F1 tertinggi (**`0.9209`** sebelum threshold tuning) dengan ukuran sangat ringan (**`11.72 KB`** estimasi / `14.88 KB` aktual).

![Visualisasi Diagram Pohon Keputusan #0](../../outputs/reports/iterasi1_figs/15_visualisasi_pohon_0.png)

2. **Diagram Pohon Keputusan (`plot_tree` Pohon #0, 4 Level Teratas):**
   - **Makna:** Menunjukkan aturan `if-else` asli yang dijalankan oleh ESP32-S3 (`sos_model.h`). Total ke-5 pohon memiliki **`211` node**, **`103` cabang `if-else`**, dan **`108` daun keputusan**.
   - **Cara baca:** Mulai dari kotak paling atas (*root*, `gz_rms <= 55.05`). Jika syarat `True` ikuti panah kiri, jika `False` ikuti panah kanan, hingga sampai ke kotak daun berwarna oranye (**Normal**) atau biru (**SOS**).

---

## 4. Diagnostik Kejujuran Model & Rencana Iterasi 2

1. **Kenapa `Accuracy` tidak dijadikan patokan tunggal?**
   Karena kelas Normal vs SOS timpang (`2611 : 215` = `12.14 : 1`), menebak "Normal terus" saja sudah menghasilkan *dummy accuracy* **`92.39%`**. Jadi metrik utama yang dipakai adalah **`F1-Score (0.9265)`**, **`PR-AUC (0.9595)`**, dan **`False Alarm per ADL`**.
2. **Evaluasi Iterasi 1:**
   Model sudah sangat layak untuk di-flash ke **ESP32-S3 SuperMini** ([`firmware_ai/sos_model.h`](../../firmware_ai/sos_model.h), `14.88 KB`, `100%` parity `g++`), dengan *Recall SOS* `96.74%` dan *False Alarm* `0%` pada jalan, diam, mengetik, dan tepuk tangan.
3. **Saran Peningkatan untuk Iterasi 2:**
   - Rekam ulang **6 klip SOS yang ditolak** (pada `S01`, `S06`, `S11`) serta tambah variasi gerakan `adl_waving` dan `adl_writing` pada `S01` dan `S02` untuk menekan 22 *false alarm* dari kedua aktivitas tersebut.
   - Uji coba *live inference* langsung di gelang ESP32-S3 untuk memastikan `P(SOS) >= 0.40` stabil pada skenario nyata.
