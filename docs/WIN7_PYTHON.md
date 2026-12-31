# پایتون ویندوز ۷

## قانون
| OS | پوشه پایتون | مدل محلی |
|----|-------------|----------|
| Win7 / 8 | `python38\` (Python 3.8) | خیر |
| Win10 / 11 | `python\` (Python 3.11) | بله |

## چرا ۳.۱۱ روی ۷ کار نمی‌کند؟
Python جدید به DLLهای ویندوز ۱۰+ نیاز دارد (`api-ms-win-core-path-...`).

## بیلد GitHub
گام **Offline Python 3.8 (Win7 GUI payload)** درخت `installer/payload/python-offline-win7-amd64` را می‌سازد.
NSIS آن را در `python38\` نصب می‌کند.

برای رد کردن (بیلد سریع‌تر فقط ۱۰/۱۱): `skip_win7_payload=true`
