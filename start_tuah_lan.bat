@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title TUAH AI - Mod Rangkaian (Tailscale)
cd /d "%~dp0"

rem Python projek: worktree git tidak menyalin .venv, jadi cuba juga repo utama.
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" if exist "%~dp0..\tuah-ai\.venv\Scripts\python.exe" set "PY=%~dp0..\tuah-ai\.venv\Scripts\python.exe"
set "PORT=8765"

rem PENTING: mod demo (TUAH_AUTH=mati) TIDAK boleh digunakan di sini. Skrip ini
rem mendengar pada IP Tailscale, jadi gerbang token WAJIB hidup walaupun .env
rem menetapkannya mati. Pemboleh ubah proses menang ke atas .env (backend/config.py).
set "TUAH_AUTH=hidup"

echo.
echo  ============================================================
echo   TUAH AI  -  Mod Rangkaian
echo   Pelayan didengar pada antara muka Tailscale (disulitkan
echo   WireGuard) atau 127.0.0.1. 0.0.0.0 TIDAK digunakan secara lalai.
echo  ============================================================
echo.

if not exist "%PY%" (
  echo   GAGAL: %PY% tidak dijumpai.
  echo   Buat semula:
  echo     uv venv --python 3.12 .venv
  echo     .venv\Scripts\python.exe -m pip install -r requirements.txt
  pause
  exit /b 1
)

echo [1/3] Mengesan antara muka rangkaian...
set "TSIP="
for /f "usebackq delims=" %%I in (`tailscale ip -4 2^>nul`) do if not defined TSIP set "TSIP=%%I"
set "HOST=127.0.0.1"
if defined TSIP (
  set "HOST=%TSIP%"
  echo   Tailscale: %TSIP%
  echo   Pelayan akan didengar pada alamat Tailscale itu SAHAJA.
) else (
  echo   Tailscale TIDAK dikesan.
  echo   Pelayan akan didengar pada 127.0.0.1 SAHAJA.
  echo.
  echo   LAN/WiFi TIDAK dibenarkan tanpa TLS. Jangan guna --host 0.0.0.0,
  echo   terowong atau proksi songsang tanpa TLS + pengesahan tambahan.
  echo   Untuk telefon: pasang Tailscale pada kedua-dua peranti, kemudian
  echo   jalankan semula skrip ini.
)
set "URL=http://%HOST%:%PORT%"

echo [2/3] Menyemak token sambungan (nilai token tidak dicetak)...
"%PY%" -m backend.auth --semak
if errorlevel 1 (
  echo.
  echo   GAGAL: token sambungan tidak dapat dimuatkan atau dijana.
  echo   Ralat sebenar dipaparkan di atas.
  echo   Ujian pantas: .venv\Scripts\python.exe -c "import backend.auth"
  pause
  exit /b 1
)

echo [3/3] Memulakan pelayan pada %HOST%:%PORT% ...
echo.
echo   Pelayar mesin ini : %URL%/
if defined TSIP echo   Telefon (Tailscale): %URL%/
echo.
echo   Token TIDAK dicetak di skrin ini. Untuk memaparkannya secara sedar:
echo     .venv\Scripts\python.exe -m backend.auth --tunjuk
echo   Kemudian masukkan token itu pada gerbang "Sambungan" di pelayar.
echo.
echo   Henti: Ctrl+C
echo.

rem Pelayar dibuka tanpa token dalam baris arahan. Token dimasukkan melalui
rem gerbang sambungan, jadi ia tidak muncul dalam sejarah proses/log konsol.
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 4; Start-Process '%URL%/'"

rem --no-access-log: klien baharu menghantar tiket WS melalui subprotokol
rem (tidak masuk log), tetapi fallback ?tiket= masih akan muncul dalam log
rem akses. Log akses dimatikan secara lalai supaya tiket tidak pernah tersimpan.
"%PY%" -m uvicorn backend.main:app --host %HOST% --port %PORT% --no-access-log
set "KOD=%ERRORLEVEL%"
if not "%KOD%"=="0" (
  echo.
  echo   Pelayan berhenti dengan kod %KOD%. Semak teks ralat di atas.
  pause
)
exit /b %KOD%
