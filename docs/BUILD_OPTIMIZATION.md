# بهینه‌سازی بیلد NSIS (Win10/11)

## پیش‌فرض سریع‌تر
- **Python 3.8 / llama Win7** فقط اگر در workflow_dispatch گزینه `skip_win7_payload=false` باشد.
- **tools/** از `actions/cache` + `bootstrap_ci` (بدون دانلود دوباره در صورت cache hit).
- **Fetch portable** سبک: فقط pip کمکی؛ باینری‌ها از bootstrap.

## مراحل سنگین باقی‌مانده
1. Offline Python 3.11 + pip (llama-cpp, customtkinter)
2. Argos packs (در صورت فعال)
3. Compile NSIS

## ابزارهای auto در bootstrap_ci
| ابزار | روش |
|-------|-----|
| ffuf, nuclei, amass | GitHub release zip |
| subfinder, httpx, katana, naabu | ProjectDiscovery |
| gitleaks, gobuster, feroxbuster | GitHub release |
| apktool | JAR release |
| jadx | zip win |
| sqlmap, nikto | git zip |
| frida, netexec | pip |

## دستی (نصب سیستم)
nmap, hashcat, ghidra
