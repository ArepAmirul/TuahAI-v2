@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title TUAH AI - Mod Rangkaian (Tailscale)
cd /d "%~dp0"

set "PY=%~dp0.venv\Scripts\python.exe"
set "PORT=8765"
set "URL=http://127.0.0.1:%PORT%"
set "ERR=%TEMP%\tuah_ralat.txt"

echo.
echo  ============================================================
echo   TUAH AI  -  Mod Rangkaian
echo   Pelayan didengar pada 0.0.0.0 supaya telefon boleh menyambung
echo   melalui Tailscale atau rangkaian setempat yang sama.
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

echo [1/4] Mengesan alamat...
set "TSIP="
for /f "usebackq delims=" %%I in (`tailscale ip -4 2^>nul`) do if not defined TSIP set "TSIP=%%I"
if defined TSIP (
  echo   Tailscale: %TSIP%
) else (
  echo   Tailscale tidak dikesan - telefon hanya boleh menyambung melalui WiFi yang sama.
)

set "LANIP="
rem ipconfig boleh memulangkan adaptor maya (VirtualBox/Hyper-V) yang telefon tidak
rem boleh capai. Python memberi antara muka yang membawa trafik keluar sebenar.
set "IF=%TEMP%\tuah_ip_%RANDOM%.txt"
"%PY%" -c "import socket;s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.connect(('8.8.8.8',80));print(s.getsockname()[0]);s.close()" > "%IF%" 2>nul
if exist "%IF%" set /p LANIP=<"%IF%"
del "%IF%" >nul 2>&1
if defined LANIP echo   Rangkaian setempat: %LANIP%

echo [2/4] Membaca token sambungan...
rem JANGAN guna `for /f` dengan petikan bersarang: cmd memulangkan kosong tanpa ralat.
set "TOKEN="
set "TF=%TEMP%\tuah_token_%RANDOM%.txt"
"%PY%" -c "from backend.auth import token_semasa;print(token_semasa())" > "%TF%" 2>"%ERR%"
if exist "%TF%" set /p TOKEN=<"%TF%"
del "%TF%" >nul 2>&1
if not defined TOKEN (
  echo   GAGAL: token tidak dapat dijana. Ralat sebenar:
  type "%ERR%" 2>nul
  echo   Ujian pantas: .venv\Scripts\python.exe -c "import backend.auth"
  pause
  exit /b 1
)
echo   Token: %TOKEN%

echo [3/4] Membuka pelayar pada mesin ini (4 saat)...
rem Token dihantar melalui FRAGMEN (#token=), bukan ?token=: pelayar tidak
rem menghantar fragmen kepada pelayan, jadi token tidak masuk log akses.
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 4; Start-Process '%URL%/#token=%TOKEN%'"

echo [4/4] Memulakan pelayan pada 0.0.0.0:%PORT% ...
echo.
echo   Mesin ini          : %URL%/
if defined TSIP echo   Telefon (Tailscale): http://%TSIP%:%PORT%/
if defined LANIP echo   Telefon (WiFi sama) : http://%LANIP%:%PORT%/
echo   Token              : %TOKEN%
echo.
if not defined TSIP if defined LANIP (
  echo   Nota: telefon mesti pada WiFi yang sama DAN Windows Firewall mesti
  echo   membenarkan port %PORT%. Jika telefon tidak dapat menyambung,
  echo   jalankan sekali dalam PowerShell sebagai Administrator:
  echo     netsh advfirewall firewall add rule name="TUAH AI %PORT%" dir=in action=allow protocol=TCP localport=%PORT%
  echo.
)
echo   Henti: Ctrl+C
echo.

"%PY%" -m uvicorn backend.main:app --host 0.0.0.0 --port %PORT%
set "KOD=%ERRORLEVEL%"
if not "%KOD%"=="0" (
  echo.
  echo   Pelayan berhenti dengan kod %KOD%. Semak teks ralat di atas.
  pause
)
exit /b %KOD%
