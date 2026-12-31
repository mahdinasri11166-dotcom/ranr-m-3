# ایجنت خودران پیشرفته (الهام ARTEX)

## پیاده‌سازی‌شده (بدون لایه ایمنی سخت جدید)
- Planner راهبردی + تاکتیکی + Critic پوشش
- گراف رابطه‌ای nodes/edges (asset → finding → evidence)
- Dedupe intent با hash
- Evidence روی دیسک
- وضعیت finding: observed / needs_review / operator_confirmed / rejected
- Multi-worker (batch؛ approval همچنان سریال)
- Dry-run
- قالب‌های web_lab / network_lab / osint_only / local_health
- گزارش JSON + MD + HTML
- merge نشست‌ها
- Kill switch
- Preflight health

## کنترل انسان (قبلی حفظ شده)
confirm شروع · تأیید هر ابزار · stop/pause · whitelist از tool_gate
