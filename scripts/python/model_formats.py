# -*- coding: utf-8 -*-
"""Supported model file formats and discovery (Win10/11 full stack)."""
from __future__ import annotations

from pathlib import Path

# Weight / package extensions the runner can attempt to load on modern Windows
MODEL_EXTENSIONS: dict[str, str] = {
    ".gguf": "gguf",
    ".ggml": "ggml",
    ".safetensors": "safetensors",
    ".onnx": "onnx",
    ".pt": "pytorch",
    ".pth": "pytorch",
    ".bin": "bin",          # HF pytorch_model.bin or legacy ggml
    ".ckpt": "pytorch",
    ".msgpack": "safetensors",  # rare; route via transformers parent
}

FORMAT_LABELS = {
    "gguf": "GGUF (llama.cpp)",
    "ggml": "GGML legacy (convert to GGUF recommended)",
    "safetensors": "SafeTensors / HuggingFace",
    "onnx": "ONNX Runtime",
    "pytorch": "PyTorch (.pt/.pth/.ckpt)",
    "bin": "Weight .bin (HF or legacy)",
    "hf_dir": "HuggingFace model folder",
}


def detect_format(path: Path | str) -> str | None:
    p = Path(path)
    if p.is_dir():
        if (p / "config.json").is_file():
            return "hf_dir"
        # folder of shards
        for q in p.iterdir():
            if q.is_file() and q.suffix.lower() in MODEL_EXTENSIONS:
                return MODEL_EXTENSIONS[q.suffix.lower()]
        return None
    return MODEL_EXTENSIONS.get(p.suffix.lower())


def is_model_file(path: Path | str) -> bool:
    return detect_format(path) is not None


def list_model_files(models_dir: Path) -> list[Path]:
    """List supported weights under models_dir (files + HF folders)."""
    models_dir = Path(models_dir)
    if not models_dir.is_dir():
        return []
    found: list[Path] = []
    seen: set[str] = set()

    def add(p: Path) -> None:
        key = str(p.resolve()).lower()
        if key not in seen:
            seen.add(key)
            found.append(p)

    for p in models_dir.iterdir():
        if p.is_file() and p.suffix.lower() in MODEL_EXTENSIONS:
            add(p)
        elif p.is_dir():
            if (p / "config.json").is_file():
                add(p)
                continue
            # one level of weight files
            for q in p.iterdir():
                if q.is_file() and q.suffix.lower() in MODEL_EXTENSIONS:
                    add(q)
            # nested common HF layout models/name/…
            for q in p.iterdir():
                if q.is_dir() and (q / "config.json").is_file():
                    add(q)
    return sorted(found, key=lambda x: x.name.lower())


def format_help() -> str:
    return (
        "فرمت‌های پشتیبانی‌شده (ویندوز ۱۰/۱۱):\n"
        "• .gguf — موتور اصلی llama.cpp (پیشنهادی، سریع و کم‌حجم)\n"
        "• پوشه HuggingFace (config.json + وزن‌ها) — transformers+torch\n"
        "• .safetensors / .pt / .pth / .ckpt / .bin — با پوشه کامل HF\n"
        "• .onnx — onnxruntime یا onnxruntime-genai\n"
        "• .ggml — قدیمی؛ بهتر است به GGUF تبدیل شود\n"
        "روی ویندوز ۷ فقط GGUF غیرفعال است (مدل محلی فقط ۱۰/۱۱).\n"
        "فایل/پوشه را در models\\ بگذارید."
    )


def backend_hint(fmt: str) -> str:
    return {
        "gguf": "llama-cpp-python یا llama-server",
        "ggml": "تبدیل به GGUF با llama.cpp convert",
        "safetensors": "pip install torch transformers accelerate",
        "hf_dir": "pip install torch transformers accelerate sentencepiece",
        "pytorch": "pip install torch transformers",
        "bin": "پوشه HF با config.json یا تبدیل به GGUF",
        "onnx": "pip install onnxruntime  یا  onnxruntime-genai",
    }.get(fmt, "")
