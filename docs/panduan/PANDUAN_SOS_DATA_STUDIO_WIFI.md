# Panduan Lengkap Penggunaan SOS Data Studio (Wi-Fi 50 Hz)

Dokumen ini adalah panduan operasional di laboratorium untuk merekam dataset primer **GY-87 (MPU6050 + HMC5883L/QMC5883L) @ 50 Hz** dari gelang **ESP32-S3 SuperMini** menggunakan aplikasi web lokal **SOS Data Studio** (`src/wifi_studio.py`).

---

## Daftar Isi

- [1. Ringkasan & Keunggulan](#1-ringkasan--keunggulan)
- [2. Persiapan Awal (Hardware & Wi-Fi)](#2-persiapan-awal-hardware--wi-fi)
- [3. Menjalankan SOS Data Studio](#3-menjalankan-sos-data-studio)
- [4. SOP Pengambilan Data per Orang di Lab](#4-sop-pengambilan-data-per-orang-di-lab)
- [5. Tabel Lengkap 9 Gerakan & Pintasan Keyboard](#5-tabel-lengkap-9-gerakan--pintasan-keyboard)
- [6. Panduan Fitur Antarmuka & Pengaturan](#6-panduan-fitur-antarmuka--pengaturan)
- [7. Kontrol Sambil Berjalan Memakai HP](#7-kontrol-sambil-berjalan-memakai-hp)
- [8. Mode Uji Simulasi (Tanpa Gelang)](#8-mode-uji-simulasi-tanpa-gelang)
- [9. Format File CSV & Langkah Training AI](#9-format-file-csv--langkah-training-ai)
- [10. Troubleshooting Cepat di Lab](#10-troubleshooting-cepat-di-lab)

---

## 1. Ringkasan & Keunggulan

- **100% Offline (Tanpa Internet / CDN):** Seluruh tampilan, font lokal (`Montserrat`), dan grafik berjalan langsung dari laptop meskipun Wi-Fi sedang tersambung ke hotspot ESP32-S3 tanpa internet.
- **Kalibrasi Cukup 1x per Orang / Tangan:** Backend menjaga **1 koneksi TCP persisten (`192.168.4.1:5000`)** di thread terpisah. Setelah kalibrasi selesai sekali, kamu bisa langsung merekam SOS (20 klip) dan seluruh 8 aktivitas normal tanpa putus koneksi atau kalibrasi ulang.
- **Anti-Lag & Stabil pada 50 Hz:** Penerimaan data TCP dipisahkan dari antarmuka browser; grafik Canvas 2D memakai *ring buffer* tetap (`Float32Array`) dengan pembaruan ~15 Hz melalui Server-Sent Events (`/api/events`).
- **Deteksi Otomatis Wi-Fi ESP32-S3:** Studio otomatis mengecek nama SSID Wi-Fi Windows dan langsung memblokir tombol rekam serta memberi peringatan merah apabila laptop belum tersambung ke **`SOS-Collector`**.
- **Siap Langsung untuk Training AI:** Setiap rekaman disimpan secara atomik (`*.tmp` ke `*.csv`) ke `data/raw/` dengan format 19 kolom yang langsung dibaca oleh `npm run ai:all`.

---

## 2. Persiapan Awal (Hardware & Wi-Fi)

1. **Firmware di Gelang ESP32-S3 SuperMini:**
   - Pastikan gelang sudah di-flash dengan firmware Wi-Fi collector dari folder [`firmware_ai/wifi_collector/esp32_s3_data_collector/`](../../firmware_ai/wifi_collector/esp32_s3_data_collector/esp32_s3_data_collector.ino) (pin bawaan: `SDA = GPIO 8`, `SCL = GPIO 9`, motor getar = `GPIO 4`).
   - Nyalakan gelang dan tunggu ~2 detik hingga motor bergetar singkat sekali tanda hotspot aktif.
2. **Sambungkan Wi-Fi Laptop ke Hotspot Gelang:**
   - **SSID:** `SOS-Collector`
   - **Password:** `soscollect`
   - **IP / Port TCP Gelang:** `192.168.4.1:5000`
3. **Pastikan Tidak Ada Skrip Lain yang Memakai Gelang:**
   - Firmware ESP32-S3 hanya menerima **1 klien TCP dalam satu waktu**. Tutup `npm run wifi:collect` atau `npm run wifi:plot` jika sebelumnya sempat dibuka.

---

## 3. Menjalankan SOS Data Studio

Buka terminal (PowerShell) di folder proyek `iot-last/`, lalu jalankan:

```powershell
npm run wifi:studio
```

- Browser akan terbuka otomatis di `http://127.0.0.1:8765`.
- Terminal juga mencetak alamat LAN (misalnya `http://192.168.4.2:8765`) apabila ingin dibuka dari browser HP.
- **Opsi tambahan (jika diperlukan):**
  ```powershell
  # Pakai port lain jika 8765 sedang terpakai
  npm run wifi:studio -- --http-port 8770

  # Jalankan tanpa membuka tab browser otomatis
  npm run wifi:studio -- --no-browser
  ```
- Untuk menutup Studio dengan aman, tekan **`Ctrl+C`** di terminal.

---

## 4. SOP Pengambilan Data per Orang di Lab

### Langkah 1: Pasang Gelang & Atur Profil Subjek
1. Pasang gelang cukup erat di pergelangan tangan subjek agar posisi modul GY-87 tidak bergeser atau melorot saat tangan diputar cepat.
2. Di baris atas (**`Sesi Rekam, S01 · Kiri`**):
   - Atur **ID Subjek** memakai tombol `-` / `+` atau ketik langsung (`S01` sampai `S20`).
   - Pilih **Pergelangan Tangan**: klik **`Kiri`** atau **`Kanan`**.

> **Aturan Penting Anti Data Leakage:** Jika orang yang sama merekam tangan kiri dan tangan kanan, **tetap pakai `ID Subjek` yang sama** (contoh: `S01` dengan pilihan `Kiri`, lalu `S01` dengan pilihan `Kanan`). Nama file akan otomatis dibedakan (`S01_left_...` vs `S01_right_...`) sementara `subject_id` tetap `S01` agar pemisahan `GroupKFold` valid secara ilmiah.

### Langkah 2: Sambungkan & Kalibrasi Gelang (Cukup 1x)
1. Periksa banner status di bawah baris sapaan:
   - Jika muncul kuning bertuliskan `Wi-Fi laptop masih di <NamaWiFi>`, pindahkan Wi-Fi laptop ke **`SOS-Collector`** terlebih dahulu.
   - Jika sudah muncul hijau **`Wi-Fi SOS-Collector terdeteksi`**, klik tombol hijau **`Sambungkan`**.
2. Ikuti **3 tanda getar kalibrasi** pada gelang (indikator `1. Diam`, `2. Putar`, `3. Aktif` ikut berubah di layar):
   - **3 getar pendek (`1. Diam`):** Tahan pergelangan **DIAM** sekitar 2 detik (mengukur bias Gyroscope & Accelerometer).
   - **1 getar panjang (`2. Putar`):** Putar pergelangan **PELAN** membentuk lingkaran ~6 detik (mengukur offset kompas Magnetometer).
   - **2 getar pendek (`3. Aktif`):** Kalibrasi selesai! Badge kanan atas berubah hijau **`ESP32-S3 Aktif`** dengan pembacaan **`50.0 Hz`** dan grafik **Sinyal GY-87** mulai bergerak.

### Langkah 3: Rekam 20 Klip SOS (`Triple Wrist Twist`)
1. Pada kartu hijau **Gerakan SOS**, tersedia dua pilihan:
   - **`Rekam SOS`** (atau tekan tombol angka **`1`**): merekam 1 klip tepat **2.5 detik** (125 baris).
   - **`5x Beruntun`**: merekam **5 klip berturut-turut** secara otomatis dengan jeda hitung mundur 2.5 detik dan bunyi tanda antar klip (cukup klik 4 kali untuk menyelesaikan kuota **20 klip**!).
2. Lakukan gerakan **Triple Wrist Twist** (putar pergelangan bolak-balik telapak atas-bawah 3x cepat dalam 1.5 hingga 2 detik) tepat setelah bunyi nada tinggi mulai.
3. Variasikan posisi subjek di antara 20 klip tersebut: **duduk**, **berdiri**, dan **tangan bertumpu di meja**.

### Langkah 4: Rekam 8 Aktivitas Normal & Penjebak
1. Klik kartu gerakan di bagian **Aktivitas Normal** (atau tekan pintasan angka **`2`** sampai **`9`**).
2. Jika opsi **Mundur 3 dtk** aktif, kamu punya 3 detik untuk bersiap (bunyi 3x pendek), lalu begitu terdengar nada tinggi panjang, lakukan gerakan secara alami sampai bunyi chime selesai (2 nada naik).
3. Rekaman berhenti dan **tersimpan otomatis** saat durasi tercapai. Kartu yang sudah terekam langsung diberi bingkai hijau dan tanda `Tersimpan 1x`, serta *progress bar* **`Progres Sesi`** (`0 / 9` menuju `9 / 9`) bertambah otomatis.

### Langkah 5: Verifikasi Kualitas & Hapus Jika Ada Take Gagal
1. Pastikan indikator di bar atas tetap di sekitar **`50.0 Hz`** dan **`0 celah`**.
2. Cek daftar file di bagian **Riwayat File**.
3. Jika subjek salah gerak, terpeleset, atau durasi kurang pas, klik tombol **`Hapus`** pada baris file terkait lalu konfirmasi di dialog, kemudian rekam ulang gerakan tersebut.

---

## 5. Tabel Lengkap 9 Gerakan & Pintasan Keyboard

| Pintasan | Kategori | Kode Activity | Nama di UI | Durasi | Target / Orang | Instruksi Singkat |
| :-: | :--- | :--- | :--- | :-: | :-: | :--- |
| **`1`** | SOS (Darurat) | `sos_wrist_twist` | **Gerakan SOS** | 2.5 dtk | **20 klip** | Putar pergelangan bolak-balik (telapak atas-bawah) 3x cepat dalam 1.5 sampai 2 detik (variasi duduk, berdiri, tangan di meja). |
| **`2`** | Harian (Normal) | `adl_idle` | **Diam Santai** | 30 dtk | 1x | Duduk atau berdiri santai dengan tangan rileks di samping tubuh atau pangkuan. |
| **`3`** | Harian (Normal) | `adl_walking` | **Jalan Cepat** | 45 dtk | 1x | Berjalan santai lalu agak cepat melintasi ruangan dengan ayunan tangan alami. |
| **`4`** | Harian (Normal) | `adl_typing` | **Main HP** | 30 dtk | 1x | Pegang ponsel lalu scrolling atau mengetik pesan seperti biasa. |
| **`5`** | Harian (Normal) | `adl_eating` | **Makan / Minum** | 30 dtk | 1x | Simulasi menyuap makanan atau mengangkat gelas minum ke arah mulut. |
| **`6`** | Harian (Normal) | `adl_reaching` | **Ambil Barang** | 30 dtk | 1x | Menjangkau, mengambil benda di meja (botol, pulpen, mouse), lalu menaruhnya kembali. |
| **`7`** | Penjebak (Hard Negative) | `adl_waving` | **Melambai** | 20 dtk | 1x | Melambaikan telapak tangan ke depan atau samping secara wajar dan ritmis. |
| **`8`** | Penjebak (Hard Negative) | `adl_clapping` | **Tepuk Tangan** | 20 dtk | 1x | Bertepuk tangan wajar dan berirama dengan kedua telapak tangan. |
| **`9`** | Penjebak (Hard Negative) | `adl_writing` | **Gagang Pintu** | 30 dtk | 1x | Simulasi memegang dan memutar handle pintu ke bawah dan ke atas berulang. |

### Pintasan Keyboard Tambahan
- **`1` sampai `9`**: Mulai merekam gerakan sesuai nomor tombol (hanya aktif jika kursor tidak sedang di dalam kotak teks `ID Subjek`).
- **`Spasi`**: Berhenti dan **Simpan** rekaman yang sedang berjalan lebih awal (sangat berguna pada mode `Stop manual`).
- **`Esc`**: **Batalkan** rekaman yang sedang berjalan (data dibuang, tidak disimpan ke disk), atau menutup modal Pengaturan / Hapus.

---

## 6. Panduan Fitur Antarmuka & Pengaturan

### Navigasi Atas & Rail Kiri Vertikal
- **`Semua`**: Menampilkan seluruh ruang kerja lengkap (SOS, Grafik 50 Hz, 8 Aktivitas, Riwayat File).
- **`Rekam`**: Menyembunyikan grafik & tabel riwayat agar tombol SOS dan 8 Aktivitas tampil penuh (nyaman saat berjalan di ruangan).
- **`Sinyal`**: Memperbesar grafik **Akselerometer (g)** & **Giroskop (deg/s)** untuk inspeksi kualitas sensor GY-87.
- **`Riwayat`**: Fokus penuh ke daftar file CSV tersimpan dan **Log perangkat**.
- **Rail Kiri Bawah**: Pintasan cepat **`Pengaturan`** (ikon roda gigi) dan **`Ganti tema`** (terang / gelap).
- **Tombol `Jeda` / `Lanjut` (di kartu Sinyal):** Membekukan tampilan grafik sementara untuk mengamati pola puncak sinyal tanpa menghentikan penerimaan atau perekaman data di latar belakang.
- **Accordion `+ Panduan gerakan` & `+ Log perangkat`:** Terlipat secara default agar layar utama lega; klik untuk membuka rincian instruksi atau log pesan TCP dari ESP32-S3.

### Modal Pengaturan Studio (Ikon Roda Gigi / Pill `3 dtk · Suara`)
1. **Opsi Rekam:**
   - **`Mundur 3 dtk`**: Memberi jeda persiapan 3 detik sebelum penyimpanan baris CSV dimulai. Matikan jika ingin merekam instan (`Instan`).
   - **`Bunyi tanda`**: Mengaktifkan bunyi Web Audio (titik mundur, nada mulai tinggi, dan chime selesai 2 nada) sehingga operator tidak perlu menatap layar saat bergerak.
   - **`Stop manual`**: Khusus 8 aktivitas normal, durasi otomatis dinonaktifkan dan rekaman terus berjalan sampai kamu menekan tombol **`Simpan`** (atau `Spasi`).
2. **Koneksi Gelang:** Mengubah IP/Port TCP (default `192.168.4.1` port `5000`).
3. **Uji Tanpa Gelang (`Uji Simulasi`):** Mengaktifkan generator GY-87 50 Hz untuk uji tampilan tanpa ESP32-S3.
4. **Akses dari HP:** Menampilkan dan menyalin URL jaringan lokal laptop.

---

## 7. Kontrol Sambil Berjalan Memakai HP

Agar sangat mudah saat merekam aktivitas **`Jalan Cepat` (45 dtk)** atau **`Gagang Pintu`**:
1. Pastikan laptop menjalankan `npm run wifi:studio` (server otomatis mengikat `0.0.0.0:8765`).
2. Buka ikon **Pengaturan** di pojok kanan atas, lalu lihat bagian **Akses dari HP** (atau lihat alamat `Buka di HP/LAN` di terminal).
3. Apabila laptop dan HP berada pada jaringan lokal yang sama (misalnya sama-sama terhubung ke router lab), buka URL `http://<IP-Laptop>:8765` di browser HP.
4. Pada layar HP (`< 680px`), seluruh tombol otomatis menyesuaikan lebar jari (`>= 44 px`), 4 tab navigasi muat rapi di atas, dan banner rekaman aktif menempel di bagian atas layar supaya tombol **`Simpan`** mudah ditekan dengan satu ibu jari.

*(Catatan: hotspot bawaan `SOS-Collector` di `collector_fw.cpp` memakai `max_connections = 1`, sehingga hanya 1 perangkat Wi-Fi yang terhubung langsung ke hotspot gelang. Jika ingin pakai HP langsung tanpa router, jalankan studio di laptop lalu pegang laptop/gunakan mode `Mundur 3 dtk` + `Bunyi tanda`.)*

---

## 8. Mode Uji Simulasi (Tanpa Gelang)

- Mode ini sengaja ditempatkan di dalam modal **Pengaturan** (`Uji Simulasi`) supaya tidak terpencet secara tidak sengaja saat pengambilan data asli di lab.
- Saat aktif, badge atas dan banner status selalu tampil berwarna **kuning (amber)** bertuliskan **`Simulasi (Non-ESP32)`** dan **`Mode Simulasi (ESP32-S3 belum terhubung)`**.
- Seluruh file dari mode simulasi disimpan terpisah di **`data/wifi_rekaman/sim_test/`**, sehingga **tidak pernah mencemari** dataset asli di `data/raw/`.
- Klik **`Putuskan`** untuk keluar dari Mode Simulasi sebelum menyambungkan ESP32-S3 asli.

---

## 9. Format File CSV & Langkah Training AI

### Format File di `data/raw/`
Nama file otomatis:
```text
<subject_id>_<hand>_<activity>_<YYYYMMDD_HHMMSS>.csv
```
Contoh:
- `S01_left_sos_wrist_twist_20261202_141520.csv`
- `S01_right_adl_walking_20261202_141805.csv`

Header 19 kolom (100% cocok dengan [`src/preprocess.py`](../../src/preprocess.py)):
```csv
timestamp_ms,ax,ay,az,acc_mag,gx,gy,gz,roll,pitch,mx,my,mz,heading,label,activity,subject_id,hand,session_id
```

### Melatih Ulang Model Setelah Data Primer Terkumpul
1. Pastikan seluruh subjek (`S01`..`S20`, kiri & kanan) sudah terekam di `data/raw/`.
2. Pindahkan atau hapus file dataset sintetis awal (`data/raw/synth_*.csv`) agar model dilatih 100% memakai data asli.
3. Jalankan satu perintah untuk *preprocess*, *benchmark*, *tuning*, *export* C++ [`firmware_ai/sos_model.h`](../../firmware_ai/sos_model.h), dan *parity test* `g++`:
   ```powershell
   npm run ai:all
   ```

---

## 10. Troubleshooting Cepat di Lab

| Masalah | Penyebab Umum | Solusi Cepat |
| :--- | :--- | :--- |
| **Muncul peringatan merah saat klik tombol rekam** | Laptop belum tersambung ke ESP32-S3 (`SOS-Collector`) atau belum klik `Sambungkan` | Pindahkan Wi-Fi laptop ke `SOS-Collector` (`soscollect`), lalu klik **`Sambungkan`** hingga badge berubah hijau `ESP32-S3 Aktif`. |
| **Banner menyebut Wi-Fi masih di jaringan lain (mis. `hann_5G`)** | Windows otomatis balik ke Wi-Fi internet karena `SOS-Collector` tidak punya akses internet | Matikan centang *Connect automatically* pada Wi-Fi kampus/HP sementara waktu, lalu sambung ulang ke `SOS-Collector`. |
| **Gagal konek ke `192.168.4.1:5000`** | Gelang mati, atau ada skrip/tab lama yang masih memegang koneksi TCP | Pastikan hanya 1 proses Studio yang jalan, matikan/nyalakan ulang ESP32-S3, lalu klik **`Sambung Ulang`**. |
| **Perubahan terbaru belum muncul / port `8765` bentrok** | Masih ada terminal `npm run wifi:studio` lama yang berjalan | Tekan **`Ctrl+C`** di terminal lama, lalu jalankan lagi `npm run wifi:studio` dan *refresh* browser (`Ctrl+F5`). |
| **Kalibrasi fase 1 (`1. Diam`) diulang terus** | Pergelangan masih goyang saat 3 getar pendek (`std_dps > 6.0`) | Letakkan tangan rileks di atas meja atau tahan diam penuh sampai terasa 1 getar panjang. |
| **Indikator `celah` bertambah (`> 0`)** | Jarak laptop dan gelang terlalu jauh atau interferensi sinyal Wi-Fi 2.4 GHz | Dekatkan laptop ke subjek (< 5 meter), lalu hapus file yang memiliki celah besar dan rekam ulang. |
| **Tidak terdengar bunyi tanda** | Volume laptop mati atau browser menahan Web Audio sebelum interaksi pertama | Naikkan volume dan pastikan centang **`Bunyi tanda`** aktif di modal Pengaturan. |
