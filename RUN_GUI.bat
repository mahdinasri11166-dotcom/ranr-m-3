@echo off
chcp 65001 >nul
@echo off
REM Elf Ranr GUI launcher — Win7 safe: never block on llama-cpp install
setlocal EnableExtensions EnableDelayedExpansion
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set "PYTHONPATH=%~dp0scripts\python;%PYTHONPATH%"
if not exist "%~dp0logs" mkdir "%~dp0logs" 2>nul
if not exist "%~dp0models" mkdir "%~dp0models" 2>nul
cd /d "%~dp0"
if not exist "%~dp0profiles" mkdir "%~dp0profiles" 2>nul
title Elf Ranr
set "GGUF_ROOT=%~dp0"
if "%GGUF_ROOT:~-1%"=="\" set "GGUF_ROOT=%GGUF_ROOT:~0,-1%"

if not exist "%~dp0logs" mkdir "%~dp0logs" 2>nul
set "LOG=%~dp0logs\launch.log"
echo ===== %DATE% %TIME% =====> "%LOG%"
echo ROOT=%GGUF_ROOT%>> "%LOG%"
REM --- OS class: Win7/8=legacy (GUI OK, no local model) ; Win10/11=modern ---
if not exist "%~dp0profiles" mkdir "%~dp0profiles" 2>nul
set "GGUF_OS_CLASS=modern"
ver | find " 6.1." >nul 2>&1 && set "GGUF_OS_CLASS=legacy"
ver | find "Version 6.1" >nul 2>&1 && set "GGUF_OS_CLASS=legacy"
ver | find " 6.2." >nul 2>&1 && set "GGUF_OS_CLASS=legacy"
ver | find "Version 6.2" >nul 2>&1 && set "GGUF_OS_CLASS=legacy"
ver | find " 6.3." >nul 2>&1 && set "GGUF_OS_CLASS=legacy"
ver | find "Version 6.3" >nul 2>&1 && set "GGUF_OS_CLASS=legacy"

call "%~dp0scripts\detect_windows.bat" 2>nul
if exist "%~dp0profiles\os_class.txt" (
  for /f "tokens=1,2 delims==" %%A in ('findstr /B /I "GGUF_OS_CLASS=" "%~dp0profiles\os_class.txt" 2^>nul') do (
    if /I "%%B"=="legacy" set "GGUF_OS_CLASS=legacy"
    if /I "%%B"=="modern" if not defined _FORCE_LEGACY set "GGUF_OS_CLASS=modern"
  )
)
REM Re-apply ver detect (authoritative for this launcher)
ver | find " 6.1." >nul 2>&1 && set "GGUF_OS_CLASS=legacy"
ver | find "Version 6.1" >nul 2>&1 && set "GGUF_OS_CLASS=legacy"
ver | find " 6.2." >nul 2>&1 && set "GGUF_OS_CLASS=legacy"
ver | find " 6.3." >nul 2>&1 && set "GGUF_OS_CLASS=legacy"

echo GGUF_OS_CLASS=!GGUF_OS_CLASS!> "%~dp0profiles\os_class.txt"
echo OS_CLASS=!GGUF_OS_CLASS!>> "%LOG%"
echo OS_CLASS_FINAL=!GGUF_OS_CLASS!>> "%LOG%"

if /I "!GGUF_OS_CLASS!"=="legacy" (
  echo python38> "%~dp0profiles\preferred_python.txt"
  echo no_local_model> "%~dp0profiles\no_local_model.flag"
  echo [INFO] Windows 7/8: GUI and tools OK — local GGUF model disabled>> "%LOG%"
  echo [INFO] Win7/8: local model requires Windows 10/11
) else (
  echo python> "%~dp0profiles\preferred_python.txt"
  if exist "%~dp0profiles\no_local_model.flag" del /f /q "%~dp0profiles\no_local_model.flag" 2>nul
  if exist "%~dp0profiles\use_server.flag" del /f /q "%~dp0profiles\use_server.flag" 2>nul
)

REM --- pick python ---
set "PY="
set "PREF="
if exist "%~dp0profiles\preferred_python.txt" (
  set /p PREF=<"%~dp0profiles\preferred_python.txt"
)

REM Pick embedded Python by OS class
if /I "!GGUF_OS_CLASS!"=="legacy" (
  if exist "%~dp0python38\python.exe" set "PY=%~dp0python38\python.exe"
  if not defined PY if exist "%~dp0installer\payload\python-offline-win7-amd64\python.exe" set "PY=%~dp0installer\payload\python-offline-win7-amd64\python.exe"
  if not defined PY if exist "C:\Python38\python.exe" set "PY=C:\Python38\python.exe"
  if not defined PY if exist "%ProgramFiles%\Python38\python.exe" set "PY=%ProgramFiles%\Python38\python.exe"
  if not defined PY if exist "%ProgramFiles(x86)%\Python38-32\python.exe" set "PY=%ProgramFiles(x86)%\Python38-32\python.exe"
  REM last resort: do NOT use python\ (3.11) on Win7 — it fails with api-ms-win-core-path
) else (
  if exist "%~dp0python\python.exe" set "PY=%~dp0python\python.exe"
  if not defined PY if exist "%~dp0python38\python.exe" set "PY=%~dp0python38\python.exe"
)

if not defined PY (
  echo [ERROR] No embedded python found ^(python\ or python38\^).
  echo [ERROR] python missing>> "%LOG%"
  pause
  exit /b 1
)

echo Trying: !PY!
echo Trying: !PY!>> "%LOG%"

REM Probe without relying on broken %% expansion after set inside blocks
set "PY_OK=0"
"!PY!" -c "import sys; print(sys.version)" >> "%LOG%" 2>&1
if not errorlevel 1 set "PY_OK=1"

if "!PY_OK!"=="0" (
  echo [WARN] Primary Python failed to start. Falling back to python38...
  echo [WARN] primary failed: !PY!>> "%LOG%"
  if exist "%~dp0python38\python.exe" (
    set "PY=%~dp0python38\python.exe"
    "!PY!" -c "import sys; print(sys.version)" >> "%LOG%" 2>&1
    if errorlevel 1 (
      echo [ERROR] python38 also failed to start.
      echo [ERROR] both pythons failed>> "%LOG%"
      type "%LOG%"
      pause
      exit /b 1
    )
    if not exist "%~dp0profiles" mkdir "%~dp0profiles" 2>nul
    echo python38> "%~dp0profiles\preferred_python.txt"
    REM keep legacy class if already legacy — do NOT force modern
    set "PY_OK=1"
  ) else (
    echo [ERROR] Python 3.11 does not run on Windows 7.
    echo [ERROR] Need folder python38\ from offline Setup (Python 3.8).
    echo [ERROR] python38 missing after fail>> "%LOG%"
    type "%LOG%"
    pause
    exit /b 1
  )
)

echo Using: !PY!
echo Using: !PY!>> "%LOG%"
echo OS_CLASS=!GGUF_OS_CLASS! PREF=!PREF!>> "%LOG%"

REM Tcl/Tk for embedded Python
for %%I in ("!PY!") do set "PYHOME=%%~dpI"
set "PATH=%PYHOME%;%PYHOME%DLLs;%PYHOME%Scripts;%~dp0tools;%~dp0tools\nmap;%~dp0bin;%PATH%"
if exist "%PYHOME%tcl\tcl8.6" set "TCL_LIBRARY=%PYHOME%tcl\tcl8.6"
if exist "%PYHOME%tcl\tk8.6" set "TK_LIBRARY=%PYHOME%tcl\tk8.6"

"!PY!" -c "import sys; print(sys.version)" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] Python failed. See logs\launch.log
  type "%LOG%"
  pause
  exit /b 1
)

REM Win7: force server mode flag, NEVER pip install llama-cpp on launch
if /I "%GGUF_OS_CLASS%"=="legacy" (
  if not exist "%~dp0profiles" mkdir "%~dp0profiles" 2>nul
  if not exist "%~dp0profiles\use_server.flag" type nul > "%~dp0profiles\use_server.flag"
  echo [INFO] Win7: use_server.flag set — skip llama-cpp bootstrap>> "%LOG%"
  echo [INFO] Win7 mode: llama-server only ^(no pip llama-cpp^)
)

REM customtkinter required for GUI
"!PY!" -c "import customtkinter" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [WARN] customtkinter missing — quick pip only ^(not full bootstrap^)
  "!PY!" -m pip install --disable-pip-version-check customtkinter >> "%LOG%" 2>&1
  "!PY!" -c "import customtkinter" >> "%LOG%" 2>&1
  if errorlevel 1 (
    echo [ERROR] customtkinter still missing. Run SETUP.bat once with internet.
    type "%LOG%"
    pause
    exit /b 1
  )
)

"!PY!" -c "import tkinter; print('tkinter OK')" >> "%LOG%" 2>&1
if errorlevel 1 (
  echo [ERROR] tkinter missing — reinstall Setup with Tcl/Tk.
  type "%LOG%"
  pause
  exit /b 1
)

REM Do NOT call post_install_bootstrap here — it can hang 30+ min on Win7 pip builds
REM Do NOT try multiple llama-cpp versions on every launch

if not exist "%~dp0scripts\python\app_hub.py" (
  echo [ERROR] scripts\python\app_hub.py missing
  pause
  exit /b 1
)

REM Modern Windows: soft llama_cpp check (no multi-version pip loop)
if /I not "%GGUF_OS_CLASS%"=="legacy" (
  "!PY!" -c "import llama_cpp" >> "%LOG%" 2>&1
  if errorlevel 1 (
    echo [INFO] llama_cpp not installed — model load needs: SETUP.bat or pip install -r requirements-modern.txt
    echo [INFO] llama_cpp missing — run SETUP once >> "%LOG%"
  ) else (
    echo [INFO] llama_cpp available >> "%LOG%"
  )
)

echo Starting Elf Ranr UI...
echo Starting UI... >> "%LOG%"
"!PY!" -u "%~dp0scripts\python\app_hub.py" >> "%LOG%" 2>&1
set ERR=!ERRORLEVEL!
echo Exit code !ERR! >> "%LOG%"
if not "!ERR!"=="0" (
  echo.
  echo [ERROR] UI exited with code !ERR!
  echo ----------------------------------------
  type "%LOG%"
  echo ----------------------------------------
  echo Log: %LOG%
  pause
  exit /b !ERR!
)
exit /b 0
