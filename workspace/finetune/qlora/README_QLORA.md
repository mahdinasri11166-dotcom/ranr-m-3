# QLoRA — Elf Ranr

## نصب
```bash
pip install torch transformers datasets accelerate peft bitsandbytes trl
```

## اجرا
```bash
python train_qlora.py
```

Base: `meta-llama/Meta-Llama-3-8B-Instruct`  
Dataset: `dataset_20261230_111627.filtered.jsonl` (138 pairs)  
Config: `qlora_config.json`

## بعد از آموزش
1. Adapter در `*_adapter`
2. (اختیاری) merge با مدل پایه
3. `convert_hf_to_gguf.py` → F16 GGUF
4. `llama-quantize ... Q4_K_M`
5. کپی به `models/` و Load در برنامه
