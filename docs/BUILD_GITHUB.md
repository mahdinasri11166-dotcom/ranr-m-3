# بیلد روی GitHub → خروجی EXE

## مراحل
1. کل پوشه `ranr7-main` را به ریپو push کنید (یا محتویات ریشه).
2. Actions → **Build NSIS Setup EXE (Windows 10/11 Offline)**
3. Artifact: `GGUF-Runner-NSIS-Setup` → `Elf-Ranr-Setup-*.exe`

## اگر خطا دیدید
| خطا | کار |
|-----|-----|
| selftest failed | `requirements-core` و importها را چک کنید |
| python-offline-amd64 missing | مرحله Offline Python 3.11 fail شده |
| tkinter failed | کپی Tcl/Tk از Python کامل runner |
| makensis failed | حجم/مسیر File در NSI |
| Setup too small | payload پر نشده |

## اختیاری
- Secrets امضا: `CODE_SIGN_PFX_BASE64`, `CODE_SIGN_PASSWORD`
- workflow_dispatch: `skip_win7_payload` (پیش‌فرض true)
