# چک‌لیست انتشار GitHub → EXE → نصب

## قبل از push
- [x] version.json = 4.61.0
- [x] installer/GGUF-Runner.nsi APP_VERSION همگام
- [x] ChatUIMixin و همه mixinهای اصلی load می‌شوند
- [x] FirstRun.bat کوتاه + گزینه رد SETUP طولانی
- [x] RUN_GUI.bat: Win7 → python38 + probe fallback
- [x] NAV کامل: خانه، چت، مدل، OSINT، Agent، Toolbox، دانش، Doctor

## GitHub
```bash
git add .
git commit -m "Elf Ranr 4.61.0 release coordinated"
git push origin main
git tag v4.61.0
git push origin v4.61.0
```
Actions → **Build NSIS Setup EXE** → Artifact: `Elf-Ranr-Setup-4.61.0.exe`

## بعد از نصب روی ویندوز
1. `%LOCALAPPDATA%\Elf-Ranr`
2. Win7: حتماً `python38\python.exe` باشد
3. `FirstRun.bat` → گزینه 1 (Quick)
4. یا مستقیم `RUN_GUI.bat`
5. مدل GGUF اختیاری در `models\`
6. بدون مدل: Agent → «فقط ابزار+RAG»

## اگر بالا نیامد
- دکمه لاگ خطا / `logs\launch.log`
- `echo python38> profiles\preferred_python.txt`
