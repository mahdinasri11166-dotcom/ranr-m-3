@echo off
set "GGUF_OS_CLASS=modern"
if not exist "%~dp0..\profiles" mkdir "%~dp0..\profiles" 2>nul
echo GGUF_OS_CLASS=modern> "%~dp0..\profiles\os_class.txt"
exit /b 0
