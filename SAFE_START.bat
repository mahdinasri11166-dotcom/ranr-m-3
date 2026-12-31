@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "profiles" mkdir "profiles" 2>nul
echo GGUF_OS_CLASS=modern> "profiles\os_class.txt"
echo python> "profiles\preferred_python.txt"
if exist "profiles\use_server.flag" del /f /q "profiles\use_server.flag" 2>nul
call "%~dp0RUN_GUI.bat"
