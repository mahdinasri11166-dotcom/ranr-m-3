@echo off
cd /d "%~dp0"
if exist "%~dp0SETUP.bat" call "%~dp0SETUP.bat"
if exist "%~dp0RUN_GUI.bat" call "%~dp0RUN_GUI.bat"
