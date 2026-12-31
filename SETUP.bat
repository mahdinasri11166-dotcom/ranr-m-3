@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Elf Ranr Setup / Repair
echo === Elf Ranr Setup — Win7 uses python38, Win10/11 uses python ===
if not exist "profiles" mkdir "profiles" 2>nul

set "LEGACY=0"
ver | find " 6.1." >nul 2>&1 && set "LEGACY=1"
ver | find "Version 6.1" >nul 2>&1 && set "LEGACY=1"
ver | find " 6.2." >nul 2>&1 && set "LEGACY=1"
ver | find " 6.3." >nul 2>&1 && set "LEGACY=1"

if "%LEGACY%"=="1" (
  echo GGUF_OS_CLASS=legacy> "profiles\os_class.txt"
  echo python38> "profiles\preferred_python.txt"
  echo 1> "profiles\no_local_model.flag"
) else (
  echo GGUF_OS_CLASS=modern> "profiles\os_class.txt"
  echo python> "profiles\preferred_python.txt"
  if exist "profiles\no_local_model.flag" del /f /q "profiles\no_local_model.flag" 2>nul
  if exist "profiles\use_server.flag" del /f /q "profiles\use_server.flag" 2>nul
)

set "PY="
if "%LEGACY%"=="1" (
  if exist "%~dp0python38\python.exe" set "PY=%~dp0python38\python.exe"
  if not defined PY if exist "C:\Python38\python.exe" set "PY=C:\Python38\python.exe"
) else (
  if exist "%~dp0python\python.exe" set "PY=%~dp0python\python.exe"
)
if not defined PY if exist "%~dp0python\python.exe" set "PY=%~dp0python\python.exe"
if not defined PY if exist "%~dp0python38\python.exe" set "PY=%~dp0python38\python.exe"
if not defined PY (
  echo [ERROR] python not found — install Setup EXE with offline payload
  pause
  exit /b 1
)
echo Python: %PY%
"%PY%" -m pip install --upgrade pip 2>nul
if "%LEGACY%"=="1" (
  if exist "%~dp0requirements-core.txt" "%PY%" -m pip install -r "%~dp0requirements-core.txt"
  echo [INFO] Win7: skip llama-cpp / local model
) else (
  if exist "%~dp0requirements-modern.txt" "%PY%" -m pip install -r "%~dp0requirements-modern.txt"
  if exist "%~dp0requirements-core.txt" "%PY%" -m pip install -r "%~dp0requirements-core.txt"
)
if exist "%~dp0scripts\python\mandatory_setup.py" "%PY%" "%~dp0scripts\python\mandatory_setup.py"
echo [OK] Setup done. Start RUN_GUI.bat or CHAT.bat
pause
