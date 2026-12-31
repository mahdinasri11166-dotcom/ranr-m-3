# بیلد GitHub → Setup EXE

## Workflow
`Build NSIS Setup EXE (Windows 10/11 Offline)` → فایل `.github/workflows/build-nsis.yml`

## خروجی
- Artifact: **Elf-Ranr-NSIS-Setup**
- فایل: `installer/Output/Elf-Ranr-Setup-<version>.exe`
- `SHA256SUMS.txt`

## پیش‌نیازهای توکار
- Python 3.11 offline در `installer/payload/python-offline-amd64`
- customtkinter + core wheels
- اسکریپت‌ها، web، docs، آیکون
- llama-cpp در صورت موفقیت pip مرحله modern

## نصب روی ویندوز ۱۰/۱۱
1. دانلود Setup از Actions Artifact یا Release
2. نصب → میانبر دسکتاپ
3. `RUN_GUI.bat` یا آیکون
4. مدل `.gguf` در `models\`
5. در صورت نیاز: `SETUP.bat` یک‌بار با اینترنت

## اگر Actions خطا داد
- Selftest: `scripts/python/selftest.py`
- Preflight: وجود payload و app.ico
- makensis: مسیر File در `GGUF-Runner.nsi`
