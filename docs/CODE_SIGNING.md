# Code Signing (اسکلت GitHub Actions)

## Secrets
| Secret | توضیح |
|--------|--------|
| `CODE_SIGN_PFX_BASE64` | محتوای فایل `.pfx` به‌صورت Base64 |
| `CODE_SIGN_PASSWORD` | رمز PFX |
| `CODE_SIGN_TIMESTAMP_URL` | اختیاری؛ پیش‌فرض `http://timestamp.digicert.com` |

### ساخت Base64 در PowerShell (محلی)
```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("C:\path\cert.pfx")) | Set-Clipboard
```

## رفتار workflow
- اگر Secrets خالی باشند → مرحله Sign **رد می‌شود** و EXE بدون امضا آپلود می‌شود.
- اگر پر باشند → `signtool sign` با SHA256 + timestamp.

## نکات
- PFX را هرگز در git commit نکنید.
- برای EV معمولاً توکن سخت‌افزاری لازم است (این اسکلت برای OV/PFX فایل است).
- بعد از امضا، Artifact همان `GGUF-Runner-NSIS-Setup` است.
