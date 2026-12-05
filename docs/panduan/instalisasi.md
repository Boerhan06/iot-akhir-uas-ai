# Panduan Instalasi Lengkap (Smart SOS Gesture Wristband)

Dokumen ini berisi daftar lengkap software, runtime, library, dan script download/instalasi yang dibutuhkan untuk menjalankan seluruh pipeline proyek **Smart SOS Gesture Wristband** (pengambilan data Wi-Fi/USB 50 Hz, cleaning data dengan `Polars`, training TinyML, verifikasi C++, hingga upload firmware ESP32-S3).

---

## 1. Daftar Software & Tools yang Dibutuhkan

| No | Tool / Software | Versi Rekomendasi | Fungsi di Proyek | Status |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Git** | Terbaru | Clone repository & manajemen versi | Wajib |
| 2 | **Python** | `3.11` atau `3.12` | Menjalankan SOS Data Studio, preprocessing, & training AI | Wajib |
| 3 | **uv (Astral)** | Terbaru | Membuat `.venv` & install paket Python (`requirements.txt`, `polars`) super cepat | Wajib |
| 4 | **Node.js + npm** | `20 LTS` / `22 LTS` | Menjalankan shortcut `npm run ...` di [package.json](../../package.json) & Firebase CLI | Wajib |
| 5 | **Polars + Dependensi Python** | Lihat [requirements.txt](../../requirements.txt) | Cleaning data, ekstraksi 38 fitur IMU, training Random Forest, & Serial USB | Wajib |
| 6 | **Arduino IDE 2 + Core `esp32:esp32`** | IDE 2.x + Core `esp32` | Compile & upload firmware ke **ESP32-S3 SuperMini** | Wajib (Hardware) |
| 7 | **Compiler C++ (`g++`)** | MinGW-w64 / GCC | Verifikasi parity 100% antara model Python dan [firmware_ai/sos_model.h](../../firmware_ai/sos_model.h) | Opsional (`ai:verify`) |
| 8 | **Firebase CLI** | `firebase-tools@latest` | Deploy rules & uji coba Firebase RTDB | Opsional |

---

## 2. Script Instalasi Cepat 1-Klik (Windows PowerShell)

Buka **PowerShell** (klik kanan Start > *Terminal / PowerShell*), lalu salin dan jalankan script berikut untuk mengunduh & memasang semua tool utama sekaligus via `winget`:

```powershell
# 1. Install Git, Python 3.12, Node.js LTS, dan Arduino IDE 2
winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements
winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements
winget install --id OpenJS.NodeJS.LTS -e --source winget --accept-package-agreements --accept-source-agreements
winget install --id ArduinoSA.IDE.stable -e --source winget --accept-package-agreements --accept-source-agreements

# 2. Install uv (Astral Python package manager)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# 3. (Opsional) Install MinGW-w64 (g++) untuk verifikasi parity C++ (npm run ai:verify)
winget install --id BrechtSanders.WinLibs.POSIX.UCRT -e --source winget --accept-package-agreements --accept-source-agreements
```

> **Penting:** Setelah script di atas selesai, **tutup PowerShell lalu buka ulang PowerShell baru** agar `PATH` untuk `git`, `python`, `node`, `npm`, `uv`, dan `g++` terbaca.

---

## 3. Instalasi Manual per Tool (Jika `winget` Tidak Tersedia)

### A. Git
- Download installer: https://git-scm.com/download/win
- Klik *Next* terus sampai selesai (biarkan opsi *Git from the command line* aktif).

### B. Python (3.11 atau 3.12)
- Download installer: https://www.python.org/downloads/
- **WAJIB centang** kotak **`Add python.exe to PATH`** di layar pertama installer sebelum klik *Install Now*.

### C. Node.js (LTS) + npm
- Download installer LTS: https://nodejs.org/
- Install dengan pengaturan default (otomatis memasang `node` dan `npm`).

### D. `uv` (Astral)
Jalankan di PowerShell:
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```
Atau via `pip` jika PowerShell script dibatasi:
```powershell
pip install uv
```

### E. Arduino IDE 2 + Core Resmi `esp32:esp32`
1. Download Arduino IDE 2: https://www.arduino.cc/en/software
2. Setelah terpasang, install core resmi **Espressif `esp32:esp32`** lewat `arduino-cli` bawaan Arduino IDE dengan script PowerShell ini:
```powershell
$cli = "$env:LOCALAPPDATA\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"
$url = "https://espressif.github.io/arduino-esp32/package_esp32_index.json"
& $cli config init --overwrite 2>$null
& $cli config add board_manager.additional_urls $url
& $cli core update-index --additional-urls $url
& $cli core install esp32:esp32 --additional-urls $url
```
*(Core Espressif cukup besar, sekitar 1.3 GB, pastikan koneksi internet stabil).*

### F. Firebase CLI (Opsional, untuk fitur RTDB)
```powershell
npm install -g firebase-tools
```

---

## 4. Setup Environment Proyek (`.venv`, `requirements.txt`, & `Polars`)

Masuk ke folder proyek (`d:\Projek\2026\iot-last`), lalu jalankan perintah berikut:

```powershell
# 1. Buat .venv & install seluruh dependensi di requirements.txt menggunakan uv
npm run setup

# 2. Install Polars ke dalam .venv untuk cleaning dataset (lihat cleaning.md)
uv pip install --python .venv\Scripts\python.exe polars
```

Daftar library Python yang terpasang otomatis dari [requirements.txt](../../requirements.txt) + `polars`:
- `numpy`, `pandas`, `polars` (olah & cleaning data CSV 50 Hz)
- `scikit-learn`, `scipy`, `joblib` (training & evaluasi model TinyML)
- `matplotlib` (grafik evaluasi, confusion matrix, ROC/PR curve)
- `pyserial` (komunikasi kabel data USB-C ke ESP32-S3)
- `ipykernel` (menjalankan notebook Jupyter di VS Code)

---

## 5. Script Cek & Verifikasi Semua Instalasi

Salin dan jalankan blok PowerShell ini di root proyek untuk memastikan seluruh tool dan library sudah siap dipakai:

```powershell
Write-Host "=== 1. CEK RUNTIME UTAMA ===" -ForegroundColor Cyan
git --version
python --version
uv --version
node --version
npm --version

Write-Host "`n=== 2. CEK COMPILER C++ (OPSIONAL) ===" -ForegroundColor Cyan
if (Get-Command g++ -ErrorAction SilentlyContinue) { g++ --version | Select-Object -First 1 } else { Write-Host "g++ belum terpasang (opsional untuk npm run ai:verify)" -ForegroundColor Yellow }

Write-Host "`n=== 3. CEK LIBRARY PYTHON DI .venv ===" -ForegroundColor Cyan
.\.venv\Scripts\python.exe -c "import numpy, pandas, polars, sklearn, scipy, matplotlib, joblib, serial; print('SEMUA LIBRARY PYTHON OK | Polars:', polars.__version__, '| Sklearn:', sklearn.__version__)"

Write-Host "`n=== 4. CEK CORE ESP32 ARDUINO ===" -ForegroundColor Cyan
$cli = "$env:LOCALAPPDATA\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"
if (Test-Path $cli) { & $cli core list } else { Write-Host "Arduino IDE belum terpasang" -ForegroundColor Yellow }
```

Jika semua tampil versi tanpa error merah, laptop sudah **100% siap** menjalankan seluruh proyek!

---

## 6. Perintah Utama Setelah Instalasi Selesai

| Perintah | Fungsi |
| :--- | :--- |
| `npm run wifi:studio` | Membuka **SOS Data Studio** (rekam data 50 Hz via Kabel USB / Wi-Fi di `http://127.0.0.1:8765`) |
| `.\.venv\Scripts\python.exe -m src.clean_dataset` | Membersihkan & mengaudit dataset mentah menggunakan `Polars` (lihat [cleaning.md](cleaning.md)) |
| `.\.venv\Scripts\python.exe -m src.preprocess --raw-dir data/cleaned` | Ekstraksi 38 fitur IMU (sliding window 2 detik @ 50 Hz) dari data bersih |
| `npm run ai:train` | Melatih & membandingkan model ML, menghasilkan grafik & laporan di `outputs/reports/` |
| `npm run ai:export` | Export model terbaik menjadi header C++ di [firmware_ai/sos_model.h](../../firmware_ai/sos_model.h) |
| `npm run ai:verify` | Verifikasi 100% parity antara prediksi Python dan C++ `sos_model.h` |
| `npm run ai:all` | Menjalankan seluruh pipeline AI (`preprocess` + `train` + `export` + `verify`) sekaligus |
