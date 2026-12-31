# نصب Elf Ranr روی ویندوز ۱۰ و ۱۱

1. فایل `Elf-Ranr-Setup-*.exe` را از GitHub Actions Artifact اجرا کنید.
2. مسیر پیش‌فرض: `%LOCALAPPDATA%\Elf-Ranr`
3. آیکون دسکتاپ ساخته می‌شود؛ Finish می‌تواند برنامه را باز کند.
4. یک‌بار در صورت نیاز `SETUP.bat` (وابستگی pip).
5. مدل `.gguf` را در `models\` بگذارید → صفحه مدل‌ها → Load.

## ابزارها
پوشه `tools\` در بیلد با `bootstrap_ci` پر می‌شود (ffuf, nuclei, jadx, …).
وضعیت: Toolbox یا دستور `tools_scan`.

## فقط Win10/11
ویندوز ۷ پشتیبانی نمی‌شود.
