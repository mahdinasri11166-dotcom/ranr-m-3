# مدیریت خطا در Python

## ماژول `error_manager.py`
| تابع | نقش |
|------|-----|
| `report_error(where, exc)` | لاگ + `logs/errors.log` + هوک UI |
| `safe_call(where, fn, ...)` | اجرا با fallback |
| `install_sys_hooks()` | `sys.excepthook` |
| `set_ui_error_hook(fn)` | نمایش در status بار |
| `recent_errors(n)` | خواندن آخر خطاها |

## فایل‌ها
- `logs/app.log` — لاگ عمومی
- `logs/errors.log` — فقط خطاها

## ایجنت
- `recent_errors`
