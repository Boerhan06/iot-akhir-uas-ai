<#
.SYNOPSIS
    Script otomatis untuk membuat repository baru di GitHub dan push project ini.

.DESCRIPTION
    Alur yang dijalankan script ini (biar gampang diingat):
    1. Cek apakah sudah login GitHub CLI (`gh auth status`).
    2. Inisialisasi Git lokal (`git init -b main`) jika folder `.git` belum ada.
    3. Pastikan identitas Git (`user.name` & `user.email`) sudah terpasang.
    4. `git add .`    -> Memasukkan semua file (kecuali yang ada di `.gitignore`) ke staging.
    5. `git commit`   -> Menyimpan snapshot perubahan di lokal.
    6. `gh repo create ... --push` -> Membuat repo baru di GitHub + hubungkan `origin` + push branch `main`.

.EXAMPLE
    # Pakai default (repo public bernama smart-sos-wristband-ai)
    .\scripts\push_to_github.ps1

.EXAMPLE
    # Custom nama repo & private
    .\scripts\push_to_github.ps1 -RepoName "iot-sos-ai" -Visibility private
#>

param(
    [string]$RepoName = "smart-sos-wristband-ai",
    [ValidateSet("public", "private")]
    [string]$Visibility = "public",
    [string]$CommitMessage = "feat: initial commit Divisi AI TinyML Smart SOS Wristband"
)

$ErrorActionPreference = "Stop"

Write-Host "=== 1. CEK LOGIN GITHUB CLI (gh) ===" -ForegroundColor Cyan
gh auth status *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[INFO] Kamu belum login ke GitHub CLI. Ikuti proses login di bawah..." -ForegroundColor Yellow
    gh auth login
    if ($LASTEXITCODE -ne 0) { throw "Login GitHub gagal." }
} else {
    Write-Host "[OK] GitHub CLI sudah login." -ForegroundColor Green
}

Write-Host "`n=== 2. INISIALISASI GIT LOKAL ===" -ForegroundColor Cyan
if (-not (Test-Path ".git")) {
    # -b main memastikan nama branch utama langsung 'main' (standar GitHub)
    git init -b main
    Write-Host "[OK] Git lokal diinisialisasi pada branch 'main'." -ForegroundColor Green
} else {
    Write-Host "[OK] Folder .git sudah ada, lanjut..." -ForegroundColor Green
}

# Pastikan identitas Git sudah diatur (wajib sebelum commit)
$gitName = git config user.name
$gitEmail = git config user.email
if ([string]::IsNullOrWhiteSpace($gitName) -or [string]::IsNullOrWhiteSpace($gitEmail)) {
    Write-Host "[INFO] Identitas Git lokal belum diatur." -ForegroundColor Yellow
    if ([string]::IsNullOrWhiteSpace($gitName)) {
        $inputName = Read-Host "Masukkan nama kamu untuk Git (mis. Burhan)"
        git config user.name "$inputName"
    }
    if ([string]::IsNullOrWhiteSpace($gitEmail)) {
        $inputEmail = Read-Host "Masukkan email GitHub kamu"
        git config user.email "$inputEmail"
    }
}

Write-Host "`n=== 3. STAGING & COMMIT PERUBAHAN ===" -ForegroundColor Cyan
# Memasukkan semua file ke staging (file di .gitignore seperti .venv/ otomatis diabaikan)
git add .

# Cek apakah ada perubahan yang siap di-commit
$status = git status --porcelain
if (-not [string]::IsNullOrWhiteSpace($status)) {
    git commit -m $CommitMessage
    Write-Host "[OK] Commit berhasil: '$CommitMessage'" -ForegroundColor Green
} else {
    Write-Host "[INFO] Tidak ada perubahan baru untuk di-commit." -ForegroundColor Yellow
}

Write-Host "`n=== 4. BUAT REPO GITHUB & PUSH ===" -ForegroundColor Cyan
$hasOrigin = (git remote) -contains "origin"
if (-not $hasOrigin) {
    # --source=.       : pakai folder ini sebagai sumber
    # --remote=origin  : otomatis set remote bernama 'origin'
    # --push           : langsung push branch 'main' ke GitHub
    $visFlag = "--$Visibility"
    gh repo create $RepoName $visFlag --source=. --remote=origin --push
    if ($LASTEXITCODE -ne 0) { throw "Gagal membuat atau push ke repository GitHub." }
    Write-Host "`n[SELESAI] Repo '$RepoName' ($Visibility) berhasil dibuat & di-push ke GitHub!" -ForegroundColor Green
} else {
    Write-Host "[INFO] Remote 'origin' sudah ada. Melakukan push ke 'origin main'..." -ForegroundColor Yellow
    git push -u origin main
    Write-Host "`n[SELESAI] Berhasil push ke GitHub!" -ForegroundColor Green
}
