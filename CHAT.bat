@echo off
cd /d "%~dp0"
if not exist "%~dp0RUN_GUI.bat" (
  echo RUN_GUI.bat missing
  pause
  exit /b 1
)
call "%~dp0RUN_GUI.bat"
