# هندلینگ خطای JavaScript (`web/index.html`)

## لایه سراسری
- `window.onerror` / `error` event → نوار قرمز پایین + پیام system در چت
- `unhandledrejection` → همان مسیر برای Promiseهای بدون catch
- `fetchJson` → timeout + abort + HTTP status

## الگوهای موجود در صفحه
- `try/catch` دور health، profiles، search، send
- AbortController برای توقف تولید
- خطاهای کاربر با `addMsg('system', ...)`

## رابط اصلی برنامه
GUI اصلی **CustomTkinter** است؛ `web/` رابط اختیاری مرورگر روی API محلی است.
