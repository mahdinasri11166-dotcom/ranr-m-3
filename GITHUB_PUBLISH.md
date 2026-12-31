# انتشار Elf Ranr روی GitHub + ساخت Setup EXE

## پیش‌نیاز
- حساب GitHub
- مخزن: `newdevelopmentir/Elf-Ranr` (یا فورک خودتان)
- روی سیستم محلی: Git

## ۱) آپلود کد

```bash
cd ranr7-main
git init
git add .
git commit -m "Elf Ranr 4.57.0 release-ready"
git branch -M main
git remote add origin https://github.com/YOUR_USER/Elf-Ranr.git
git push -u origin main
```

اگر مخزن از قبل وجود دارد:

```bash
git remote set-url origin https://github.com/YOUR_USER/Elf-Ranr.git
git push -u origin main
```

## ۲) ساخت نصب‌کننده EXE (GitHub Actions)

Workflow اصلی: **`.github/workflows/build-nsis.yml`**

- روی هر push به `main`/`master` یا تگ `v*` اجرا می‌شود
- یا دستی: **Actions → Build NSIS Setup EXE → Run workflow**

خروجی:
- Artifact: `GGUF-Runner-NSIS-Setup`
- فایل: `Elf-Ranr-Setup-<version>.exe` (مثلاً `Elf-Ranr-Setup-4.57.0.exe`)
- روی تگ `v*` به‌صورت خودکار در **GitHub Releases** منتشر می‌شود

### تگ نسخه و Release

```bash
git tag v4.57.0
git push origin v4.57.0
```

## ۳) نصب روی ویندوز کاربر

1. دانلود `Elf-Ranr-Setup-*.exe` از Releases یا Artifacts  
2. اجرا (بدون نیاز ادمین — نصب در `%LOCALAPPDATA%\Elf-Ranr`)  
3. در پایان، **Launch Elf Ranr** را بزنید  
4. اگر وابستگی کم بود: یک‌بار `SETUP.bat`  
5. مدل GGUF را در پوشه `models` بگذارید

## ۴) اجرای بدون Setup (قابل حمل)

```text
SETUP.bat      → نصب پکیج‌های پایتون
RUN_GUI.bat    → اجرای رابط
CHAT.bat       → میانبر چت/GUI
```

## ۵) بررسی سلامت قبل از انتشار

- CI Selftest روی `scripts/python/**` اجرا می‌شود  
- Selftest داخل workflow NSIS قبل از بیلد اجرا می‌شود  
- نسخه از `version.json` به `installer/GGUF-Runner.nsi` همگام می‌شود  

## نکات
- بیلد NSIS کامل (Python آفلاین + payload) روی `windows-latest` حدود ۳۰–۱۸۰ دقیقه طول می‌کشد  
- فایل‌های بزرگ `models/*.gguf` و `installer/payload` در git نباید commit شوند (`.gitignore`)  
- آیکون: `installer/assets/app.ico`
