@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title TUAH AI - Pendamping Digital Berjiwa Melayu
cd /d "%~dp0"

echo.
echo  ============================================================
echo   TUAH AI  -  TUAH Intelligence System
echo   Warisan bangsa, kecerdasan masa hadapan.
echo  ============================================================
echo.

set "PY=%~dp0.venv\Scripts\python.exe"
set "PORT=8765"
set "URL=http://127.0.0.1:%PORT%"

echo [1/5] Memeriksa virtual environment...
if not exist "%PY%" (
  echo   GAGAL: %PY% tidak dijumpai.
  echo   Buat semula:  uv venv --python 3.12 .venv
  echo   Kemudian:     .venv\Scripts\python.exe -m pip install -r requirements.txt
  pause
  exit /b 1
)
"%PY%" -c "import sys;print('   Python', sys.version.split()[0])"

echo [2/5] Memeriksa pakej...
"%PY%" -c "import fastapi, uvicorn, pydantic;print('   fastapi', fastapi.__version__, '| uvicorn', uvicorn.__version__)" 2>nul
if errorlevel 1 (
  echo   GAGAL: pakej FastAPI/Uvicorn tidak lengkap.
  echo   Jalankan:  .venv\Scripts\python.exe -m pip install -r requirements.txt
  pause
  exit /b 1
)

echo [3/5] Memeriksa konfigurasi .env...
set "ADA_KUNCI="
if not exist ".env" (
  echo   AMARAN: .env tiada. Warkah memerlukan TUAH_LLM_API_KEY.
) else (
  echo   .env dijumpai.
  for /f "usebackq tokens=2 delims==" %%A in (`findstr /b /c:"TUAH_LLM_API_KEY=" ".env"`) do if not "%%A"=="" set "ADA_KUNCI=1"
  if not defined ADA_KUNCI for /f "usebackq tokens=2 delims==" %%A in (`findstr /b /c:"DEEPSEEK_API_KEY=" ".env"`) do if not "%%A"=="" set "ADA_KUNCI=1"
)
if defined ADA_KUNCI (
  echo   Kunci model bahasa: DIKESAN ^(nilai tidak dipaparkan^).
) else (
  echo   AMARAN: tiada kunci model. Warkah akan melaporkan "belum disambungkan".
  echo   Tetapkan TUAH_LLM_API_KEY=... dalam .env
)

echo [3b/5] Memeriksa mod pengesahan...
rem Mod dibaca daripada backend.auth supaya .bat dan pelayan tidak pernah
rem tidak selaras. Fail sementara: %TEMP% ditulis dan dipadam semula.
set "AUTH_MOD="
"%PY%" -m backend.auth --mod > "%TEMP%\tuah-auth-mod.txt" 2>nul
if exist "%TEMP%\tuah-auth-mod.txt" set /p AUTH_MOD=<"%TEMP%\tuah-auth-mod.txt"
del "%TEMP%\tuah-auth-mod.txt" >nul 2>nul
if /i "!AUTH_MOD!"=="mati" (
  echo   MOD DEMO: gerbang token DIMATIKAN. Hanya mesin ini boleh menyambung.
  echo   Aktifkan semula: tetapkan TUAH_AUTH=hidup dalam .env
) else (
  echo   Gerbang token hidup. Menyemak token sambungan...
  "%PY%" -m backend.auth --semak 2>nul
  if errorlevel 1 (
    echo   GAGAL: token sambungan tidak sah atau tidak boleh dijana.
    echo   Tetapkan TUAH_AUTH_TOKEN ^(>= 32 aksara, bercampur^) dalam .env, atau padam data\sesi.token.
    pause
    exit /b 1
  )
  echo   Token sah. Papar bila perlu ^(untuk gerbang pelayar^):
  echo     .venv\Scripts\python.exe -m backend.auth --tunjuk
)

echo [4/5] Memeriksa port %PORT%...
set "PID_LAMA="
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /r /c:":%PORT% .*LISTENING"') do set "PID_LAMA=%%P"
if defined PID_LAMA (
  echo   AMARAN: port %PORT% sudah digunakan oleh PID !PID_LAMA!.
  echo   Kemungkinan besar TUAH sudah berjalan. Membuka %URL% dan berhenti
  echo   supaya tidak ada dua pelayan pada port yang sama.
  start "" "%URL%"
  timeout /t 3 >nul
  exit /b 0
)

echo [5/5] Memulakan pelayan...
echo   URL : %URL%
echo   Henti: Ctrl+C
echo.
"%PY%" -m uvicorn backend.main:app --host 127.0.0.1 --port %PORT% --no-access-log
set "KOD=%ERRORLEVEL%"
if not "%KOD%"=="0" (
  echo.
  echo   Pelayan berhenti dengan kod %KOD%.
  echo   Semak teks ralat di atas. Ujian pantas:
  echo     .venv\Scripts\python.exe -m pytest -q
  echo   Jika port bertembung, tutup proses lama atau jalankan --port 8766.
  pause
)
exit /b %KOD%

"""
cd C:\Users\arifa\tuah-ai
.\start_tuah.bat
"""