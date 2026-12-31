# مدیریت وابستگی‌ها

## لایه‌ها
| فایل | نقش |
|------|-----|
| `requirements-core.txt` | GUI: customtkinter, requests, psutil, Pillow, numpy, pypdf |
| `requirements-modern.txt` | core + `llama-cpp-python` (Win10/11) |
| `requirements-optional.txt` | Argos, torch, … اختیاری |
| Offline payload در CI | embed Python 3.11 + pip همان فایل‌ها |

## ترتیب نصب
1. Setup EXE → `python\` embed
2. `mandatory_setup.py` / `SETUP.bat`
3. `pip install -r requirements-modern.txt`

## GPU (اختیاری)
نگاه کنید به `docs/CUDA_GPU.md` — wheel CUDA جدا از CPU پیش‌فرض PyPI.
