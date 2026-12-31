# بهینه‌سازی بیلد CI

## کش‌ها
- `actions/setup-python` pip cache
- `offline-py311-*`: درخت Python آفلاین + wheel cache + llama-server
- `tools-win-amd64-*`: ابزارهای portable

## ورودی‌های workflow_dispatch
| ورودی | پیش‌فرض | اثر |
|--------|---------|-----|
| `skip_win7_payload` | true | رد Win7 |
| `skip_argos_packs` | true | رد بسته‌های Argos (حجم/زمان) |
| `fast_nsis` | true | zlib به‌جای lzma |
| `force_tools_bootstrap` | false | اجبار دانلود ابزار |

## انتظار زمان
- بیلد اول: طولانی (دانلود Python + pip)
- بیلد بعدی با cache hit: کوتاه‌تر (رد embed/pip core)

## کیفیت EXE
- `fast_nsis=true`: ساخت سریع‌تر، فایل کمی بزرگ‌تر
- `fast_nsis=false`: فشرده‌سازی lzma قوی‌تر
