# GPU / CUDA (ویندوز ۱۰ و ۱۱)

چرخ پیش‌فرض `llama-cpp-python` از PyPI اغلب **CPU** است.

## نصب CUDA (اختیاری)
1. درایور NVIDIA + CUDA Toolkit هم‌خوان
2. در پوشه نصب:
```bat
python\python.exe -m pip uninstall -y llama-cpp-python
python\python.exe -m pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu122
```
(آدرس wheel را با نسخه CUDA خودتان عوض کنید.)

3. در برنامه: مدل‌ها → Auto-tune یا پروفایل «کیفیت» با n_gpu_layers بالا

## پروفایل‌ها
- fast: CPU، ctx 2048
- balanced: ctx 4096، layers محدود
- quality: ctx 8192، layers حداکثر
