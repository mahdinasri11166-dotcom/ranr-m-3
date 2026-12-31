# معماری CI/CD

```
Push / PR / Tag / workflow_dispatch
        │
        ├─ test.yml (ubuntu) ── SemVer + requirements-core + light checks
        ├─ ci-selftest.yml (windows) ── AST + selftest + TOOLS count
        └─ build-nsis.yml (windows-latest) ── Offline payload + tools cache
                 │
                 ├─ Selftest (hard fail)
                 ├─ Sync version.json → NSI
                 ├─ Python 3.11 offline (+ optional Win7 if dispatch)
                 ├─ Cache tools/ + bootstrap_ci
                 ├─ Verify payload + pip
                 ├─ makensis → Elf-Ranr-Setup-*.exe
                 ├─ Sign (optional secrets)
                 └─ Upload artifact / Release on tag
```

## نقاط شکست
| مرحله | اثر |
|--------|------|
| Selftest fail | کل بیلد NSIS متوقف |
| python-offline-amd64 missing | Verify payload throw |
| makensis fail | بدون EXE |
| Sign بدون secret | Skip، EXE بدون امضا |

## بهینه‌سازی فعلی
- رد پیش‌فرض payload Win7
- cache ابزارها
- bootstrap فقط missing
