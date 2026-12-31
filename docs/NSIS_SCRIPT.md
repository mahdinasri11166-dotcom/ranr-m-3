# جزئیات اسکریپت NSIS (`installer/GGUF-Runner.nsi`)

## جریان
`.onInit` (Win10+ و x64) → Welcome → Directory → InstFiles → Finish (اجرای RUN_GUI)

## Sectionها
| Section | محتوا |
|---------|--------|
| SecMain (RO) | batها، scripts، docs، profiles، tools، python offline، رجیستری، mandatory_setup |
| SecDesktop (RO) | میانبر دسکتاپ |
| SecStart (RO) | منوی استارت + Setup + Uninstall |

## فشرده‌سازی
`SetCompressor lzma` بدون SOLID — نصب سریع‌تر روی سیستم کاربر

## Uninstall
models / logs / sessions / workspace حذف نمی‌شوند (داده کاربر)

## محدودیت
NSIS فایل‌های خیلی بزرگ (>~2GB در برخی حالت‌ها) و mmap؛ payload python+tools را سبک نگه دارید.
