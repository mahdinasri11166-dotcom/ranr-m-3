# راهنمای ARTEX Pro

## ورود
- نوار کناری: **ARTEX**
- کنسول عملیات خودران چندلایه

## معماری
1. **Strategic Planner** — فازها بر اساس قالب/هدف
2. **Tactical Intents** — صف ابزار با اولویت ریسک (کم‌خطر اول)
3. **Critic Coverage** — شکاف پوشش و پیشنهاد refill
4. **Risk Summary** — posture: nominal / watch / elevated / dry-run
5. **Evidence + Graph** — شواهد روی دیسک و گراف دارایی

## مراحل کار
1. قالب امن (`local_health` / `ops_hardening`) + **Dry-run**
2. هدف + Target
3. **ایجاد** → فازها و صف
4. **شروع** → تأیید کلی و تأیید هر ابزار (HITL)
5. تب‌ها: رویداد · خط‌زمان · Critic · گراف · یافته · گزارش
6. توقف / مکث / Kill

## قالب‌های مهم
| قالب | کاربرد |
|------|--------|
| local_health | سلامت محلی (امن‌ترین) |
| ops_hardening | سلامت + دیسک + دانش |
| passive_recon | DNS/WHOIS بدون اسکن تهاجمی |
| api_surface | سطح HTTP/API |
| email_intel | OSINT ایمیل |
| adaptive_lab | مسیر بر اساس نوع Target |
| full_lab | لاب چندفازی کامل |

## خروجی
گزارش JSON + Markdown + HTML در workspace/artex

## ایمنی
بدون تأیید اپراتور ابزار اجرا نمی‌شود (مگر Dry-run که فقط شبیه‌سازی است).
