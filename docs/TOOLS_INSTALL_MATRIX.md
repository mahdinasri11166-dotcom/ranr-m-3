# ماتریس نصب ابزارها

## خودکار در GitHub Actions → پوشه tools/ → داخل Setup EXE

| ID | روش | منبع |
|----|-----|------|
| ffuf | github zip | ffuf/ffuf |
| nuclei | github zip | projectdiscovery/nuclei |
| amass | github zip | owasp-amass/amass |
| subfinder | github zip | projectdiscovery/subfinder |
| httpx | github zip | projectdiscovery/httpx |
| katana | github zip | projectdiscovery/katana |
| naabu | github zip | projectdiscovery/naabu |
| gitleaks | github zip | gitleaks/gitleaks |
| gobuster | github zip | OJ/gobuster |
| feroxbuster | github zip | epi052/feroxbuster |
| apktool | github jar | iBotPeaches/Apktool |
| jadx | github zip | skylot/jadx |
| sqlmap | git zip | sqlmapproject/sqlmap |
| nikto | git zip | sullo/nikto |
| frida | pip | frida-tools |
| netexec | pip | netexec |

## نصب نمی‌شود در CI (دستی روی سیستم کاربر)
| ID | دلیل |
|----|------|
| nmap | نصب‌کننده رسمی / لایسنس توزیع |
| hashcat | بسته بزرگ / جدا |
| ghidra | چند صد مگابایت+ |

بعد از نصب برنامه: Toolbox یا `tools_scan` / `tools_auto_install confirm=true`
