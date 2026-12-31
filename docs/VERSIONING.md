# مدیریت نسخه

## منبع واحد
فایل **`version.json`** در ریشه پروژه.

```json
{
  "version": "4.72.2",
  "name": "Elf Ranr",
  "notes": "..."
}
```

## همگام‌سازی
- CI: مرحله `Sync APP_VERSION from version.json` → `installer/GGUF-Runner.nsi`
- کد: `version_mgr.sync_nsi()` / ابزار `sync_nsi_version`
- UI: `hub_bootstrap.read_version()`

## ابزارهای ایجنت
- `version_status` — مقایسه json و NSI
- `get_version_string`
- `check_github_update` — مقایسه با GitHub Releases

## قرارداد
SemVer تقریبی: `MAJOR.MINOR.PATCH` (مثلاً 4.72.1)
