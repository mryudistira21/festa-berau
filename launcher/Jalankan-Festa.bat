@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Festa Berau
chcp 65001 >nul 2>&1

rem ==================================================================
rem  Festa Berau - launcher kecil untuk Windows
rem
rem  Pertama kali: mengunduh uv (pengelola Python), kode Festa terbaru,
rem  Python 3.11 dan paket-paketnya (beberapa menit). Berikutnya cepat.
rem  Setiap dijalankan, kode Festa diperbarui otomatis jika ada internet.
rem
rem  Portabel: semua file (Python, kode, data) disimpan di folder
rem  "FestaBerau" di sebelah file .bat ini. Simpan .bat dan folder itu
rem  bersama-sama. Hapus folder itu untuk uninstall.
rem  Jika folder ini tidak bisa ditulisi, dipakai %LOCALAPPDATA%\FestaBerau.
rem ==================================================================

if not defined FESTA_REPO set "FESTA_REPO=mryudistira21/festa-berau"
if not defined FESTA_BRANCH set "FESTA_BRANCH=main"

if not defined FESTA_HOME set "FESTA_HOME=%~dp0FestaBerau"
if not exist "%FESTA_HOME%\data" mkdir "%FESTA_HOME%\data" >nul 2>&1
copy /y nul "%FESTA_HOME%\data\.write-test" >nul 2>&1
if exist "%FESTA_HOME%\data\.write-test" goto home_ok
set "FESTA_HOME=%LOCALAPPDATA%\FestaBerau"
if not exist "%FESTA_HOME%\data" mkdir "%FESTA_HOME%\data"
:home_ok
del /q "%FESTA_HOME%\data\.write-test" >nul 2>&1

set "UV_DIR=%FESTA_HOME%\uv"
set "UV_EXE=%UV_DIR%\uv.exe"
set "VENV_DIR=%FESTA_HOME%\venv"
set "PY_EXE=%VENV_DIR%\Scripts\python.exe"
set "APP_DIR=%FESTA_HOME%\app"
set "DL_DIR=%FESTA_HOME%\_download"
set "FESTA_DB_PATH=%FESTA_HOME%\data\festa_berau.db"
set "UV_CACHE_DIR=%FESTA_HOME%\uv-cache"
set "UV_PYTHON_INSTALL_DIR=%FESTA_HOME%\python"
set "PYTHONUTF8=1"
set "PS=powershell -NoProfile -ExecutionPolicy Bypass -Command"

echo.
echo   ===============  Festa Berau  ===============
echo   Folder: "%FESTA_HOME%"
echo.

rem ---------------- 1. uv -----------------------------------------
if exist "%UV_EXE%" goto have_uv
echo [1/4] Mengunduh uv (pengelola Python)...
%PS% "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $z=Join-Path $env:TEMP 'festa-uv.zip'; Invoke-WebRequest -UseBasicParsing 'https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip' -OutFile $z; Expand-Archive -Force $z $env:UV_DIR; Remove-Item $z; $u=Get-ChildItem $env:UV_DIR -Recurse -Filter uv.exe | Select-Object -First 1; if ($u -and $u.DirectoryName -ne $env:UV_DIR) { Copy-Item $u.FullName $env:UV_DIR }"
if not exist "%UV_EXE%" goto fail_uv
:have_uv

rem ---------------- 2. kode Festa ----------------------------------
if not defined FESTA_SOURCE_DIR goto download_code
set "APP_DIR=%FESTA_SOURCE_DIR%"
echo [2/4] Memakai kode lokal: "%APP_DIR%"
goto have_code

:download_code
echo [2/4] Mengambil versi terbaru Festa...
%PS% "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; $d=$env:DL_DIR; if (Test-Path $d) { Remove-Item -Recurse -Force $d }; New-Item -ItemType Directory $d | Out-Null; $z=Join-Path $d 'festa.zip'; Invoke-WebRequest -UseBasicParsing ('https://github.com/' + $env:FESTA_REPO + '/archive/refs/heads/' + $env:FESTA_BRANCH + '.zip') -OutFile $z; Expand-Archive -Force $z (Join-Path $d 'x'); $src=Get-ChildItem (Join-Path $d 'x') -Directory | Select-Object -First 1; if (-not (Test-Path (Join-Path $src.FullName 'streamlit_app.py'))) { throw 'arsip tidak valid' }; $app=$env:APP_DIR; $old=$app + '_old'; if (Test-Path $old) { Remove-Item -Recurse -Force $old -ErrorAction SilentlyContinue }; if (Test-Path $app) { Rename-Item $app (Split-Path $old -Leaf) }; Move-Item $src.FullName $app; Remove-Item -Recurse -Force $old -ErrorAction SilentlyContinue; Remove-Item -Recurse -Force $d -ErrorAction SilentlyContinue"
if not errorlevel 1 goto have_code
if not exist "%APP_DIR%\streamlit_app.py" goto fail_code
echo     Tidak bisa memperbarui (offline?) - memakai versi yang sudah tersimpan.

:have_code

rem ---------------- 3. Python + paket ------------------------------
echo [3/4] Menyiapkan Python dan paket (pertama kali bisa beberapa menit)...
if exist "%PY_EXE%" goto have_venv
"%UV_EXE%" venv --python 3.11 "%VENV_DIR%"
if errorlevel 1 goto fail_python
:have_venv
"%UV_EXE%" pip install --quiet --python "%PY_EXE%" -r "%APP_DIR%\requirements.txt"
if not errorlevel 1 goto deps_ok
"%PY_EXE%" -c "import streamlit" >nul 2>&1
if errorlevel 1 goto fail_deps
echo     Paket tidak bisa diperbarui (offline?) - memakai paket yang sudah ada.
:deps_ok

rem ---------------- 4. jalankan ------------------------------------
set "LAUNCHER=%APP_DIR%\desktop\festa_desktop.py"
if not exist "%LAUNCHER%" goto fail_code
if "%FESTA_LAUNCHER_TEST%"=="1" goto self_test

echo [4/4] Membuka Festa di browser...
echo.
"%PY_EXE%" "%LAUNCHER%" --browser
set "RC=%errorlevel%"
if not "%RC%"=="0" pause
exit /b %RC%

:self_test
echo [4/4] Self-test...
"%PY_EXE%" "%LAUNCHER%" --self-test
exit /b %errorlevel%

rem ---------------- pesan error ------------------------------------
:fail_uv
echo.
echo GAGAL mengunduh uv. Periksa koneksi internet lalu coba lagi.
goto fail_end
:fail_code
echo.
echo GAGAL mengambil kode Festa. Periksa koneksi internet lalu coba lagi.
goto fail_end
:fail_python
echo.
echo GAGAL menyiapkan Python. Periksa koneksi internet lalu coba lagi.
goto fail_end
:fail_deps
echo.
echo GAGAL memasang paket Python. Periksa koneksi internet lalu coba lagi.
goto fail_end
:fail_end
if not "%FESTA_LAUNCHER_TEST%"=="1" pause
exit /b 1
