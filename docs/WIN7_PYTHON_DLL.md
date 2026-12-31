# Windows 7: api-ms-win-core-path-l1-1-0.dll missing

## Cause
Modern embedded Python (`python\`, 3.9+) needs Windows APIs not present on Windows 7.
Error: `api-ms-win-core-path-l1-1-0.dll is missing`.

## Fix
1. Use **python38** (Python 3.8) shipped in full offline Setup.
2. Launch only via `RUN_GUI.bat` / `CHAT.bat` (not by double-clicking `python\python.exe`).
3. After detect, `profiles\preferred_python.txt` should contain `python38`.

## Quick manual fix
```bat
cd %LOCALAPPDATA%\Elf-Ranr
echo python38> profiles\preferred_python.txt
RUN_GUI.bat
```

If `python38\python.exe` does not exist, reinstall the **full offline** Setup EXE that includes the Win7 payload.
