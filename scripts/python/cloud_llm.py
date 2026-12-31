# -*- coding: utf-8 -*-
"""
Cloud LLM providers: OpenAI-compatible + Gemini.
Keys from env or profiles/cloud_api.json (never commit secrets).
"""
from __future__ import annotations

import json
import os
import urllib.request
import urllib.error
from pathlib import Path
from typing import Any

from config_loader import ROOT, workspace_dir

# Preset catalog: id → base URL + default model + optional env key name
# Selecting a preset fills base_url + model; user only pastes API key.
PROVIDERS: dict[str, dict[str, Any]] = {
    "openai": {
        "label": "ChatGPT (OpenAI)",
        "base": "https://api.openai.com/v1",
        "env": "OPENAI_API_KEY",
        "default_model": "gpt-4o-mini",
        "models": ["gpt-4o", "gpt-4o-mini", "gpt-4.1", "gpt-4.1-mini", "o3-mini", "o1-mini"],
    },
    "grok": {
        "label": "Grok (xAI)",
        "base": "https://api.x.ai/v1",
        "env": "XAI_API_KEY",
        "default_model": "grok-2-latest",
        "models": ["grok-2-latest", "grok-2", "grok-beta", "grok-3"],
    },
    "deepseek": {
        "label": "DeepSeek",
        "base": "https://api.deepseek.com/v1",
        "env": "DEEPSEEK_API_KEY",
        "default_model": "deepseek-chat",
        "models": ["deepseek-chat", "deepseek-reasoner", "deepseek-coder"],
    },
    "gemini": {
        "label": "Gemini (Google)",
        "base": "https://generativelanguage.googleapis.com/v1beta",
        "env": "GEMINI_API_KEY",
        "default_model": "gemini-2.0-flash",
        "models": ["gemini-2.0-flash", "gemini-2.0-flash-lite", "gemini-1.5-pro", "gemini-1.5-flash", "gemini-2.5-pro"],
    },
    "claude_openrouter": {
        "label": "Claude via OpenRouter",
        "base": "https://openrouter.ai/api/v1",
        "env": "OPENROUTER_API_KEY",
        "default_model": "anthropic/claude-3.5-sonnet",
        "models": [
            "anthropic/claude-3.5-sonnet",
            "anthropic/claude-3.7-sonnet",
            "anthropic/claude-sonnet-4",
            "anthropic/claude-3-haiku",
            "anthropic/claude-3-opus",
        ],
    },
    "openrouter": {
        "label": "OpenRouter (چند مدل)",
        "base": "https://openrouter.ai/api/v1",
        "env": "OPENROUTER_API_KEY",
        "default_model": "openrouter/auto",
        "models": [
            "openrouter/auto",
            "google/gemini-2.0-flash-001",
            "meta-llama/llama-3.3-70b-instruct",
            "qwen/qwen-2.5-72b-instruct",
            "mistralai/mistral-large",
            "deepseek/deepseek-chat",
            "x-ai/grok-2",
        ],
    },
    "anthropic": {
        "label": "Claude (Anthropic Messages API)",
        "base": "https://api.anthropic.com/v1",
        "env": "ANTHROPIC_API_KEY",
        "default_model": "claude-3-5-sonnet-latest",
        "models": [
            "claude-3-5-sonnet-latest",
            "claude-3-7-sonnet-latest",
            "claude-3-5-haiku-latest",
            "claude-3-opus-latest",
        ],
        "api_style": "anthropic",
    },
    "mistral": {
        "label": "Mistral",
        "base": "https://api.mistral.ai/v1",
        "env": "MISTRAL_API_KEY",
        "default_model": "mistral-small-latest",
        "models": ["mistral-small-latest", "mistral-large-latest", "codestral-latest", "open-mistral-nemo"],
    },
    "groq": {
        "label": "Groq",
        "base": "https://api.groq.com/openai/v1",
        "env": "GROQ_API_KEY",
        "default_model": "llama-3.3-70b-versatile",
        "models": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768", "gemma2-9b-it"],
    },
    "together": {
        "label": "Together AI",
        "base": "https://api.together.xyz/v1",
        "env": "TOGETHER_API_KEY",
        "default_model": "meta-llama/Meta-Llama-3.1-70B-Instruct-Turbo",
        "models": [
            "meta-llama/Meta-Llama-3.1-70B-Instruct-Turbo",
            "meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo",
            "Qwen/Qwen2.5-72B-Instruct-Turbo",
            "deepseek-ai/DeepSeek-V3",
        ],
    },
    "fireworks": {
        "label": "Fireworks",
        "base": "https://api.fireworks.ai/inference/v1",
        "env": "FIREWORKS_API_KEY",
        "default_model": "accounts/fireworks/models/llama-v3p1-70b-instruct",
        "models": [
            "accounts/fireworks/models/llama-v3p1-70b-instruct",
            "accounts/fireworks/models/qwen2p5-72b-instruct",
        ],
    },
    "qwen": {
        "label": "Qwen (DashScope سازگار)",
        "base": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "env": "DASHSCOPE_API_KEY",
        "default_model": "qwen-plus",
        "models": ["qwen-plus", "qwen-turbo", "qwen-max", "qwen2.5-72b-instruct"],
    },
    "perplexity": {
        "label": "Perplexity",
        "base": "https://api.perplexity.ai",
        "env": "PERPLEXITY_API_KEY",
        "default_model": "sonar",
        "models": ["sonar", "sonar-pro", "sonar-reasoning"],
    },
    "azure_openai": {
        "label": "Azure OpenAI (custom base)",
        "base": "",
        "env": "AZURE_OPENAI_API_KEY",
        "default_model": "gpt-4o",
        "models": ["gpt-4o", "gpt-4o-mini", "gpt-4.1"],
        "hint": "base را از پورتال Azure پر کنید (.../openai/deployments/... یا endpoint/v1)",
    },
    "ollama": {
        "label": "Ollama محلی",
        "base": "http://127.0.0.1:11434/v1",
        "env": "",
        "default_model": "llama3.2",
        "models": ["llama3.2", "llama3.1", "qwen2.5", "mistral", "deepseek-r1"],
        "no_key": True,
    },
    "lmstudio": {
        "label": "LM Studio محلی",
        "base": "http://127.0.0.1:1234/v1",
        "env": "",
        "default_model": "local-model",
        "models": ["local-model"],
        "no_key": True,
    },
    "custom": {
        "label": "سفارشی (OpenAI-compatible)",
        "base": "",
        "env": "",
        "default_model": "",
        "models": [],
        "hint": "آدرس کامل base مثل https://host/v1 را وارد کنید",
    },
}


def provider_menu_labels() -> list[str]:
    """Labels for UI dropdown (stable order)."""
    order = [
        "grok", "deepseek", "openai", "gemini", "claude_openrouter", "anthropic",
        "openrouter", "mistral", "groq", "together", "fireworks", "qwen",
        "perplexity", "azure_openai", "ollama", "lmstudio", "custom",
    ]
    out = []
    for k in order:
        if k in PROVIDERS:
            out.append(f"{PROVIDERS[k].get('label') or k}|{k}")
    for k in PROVIDERS:
        if k not in order:
            out.append(f"{PROVIDERS[k].get('label') or k}|{k}")
    return out


def _cfg_path() -> Path:
    return ROOT / "profiles" / "cloud_api.json"


def load_cloud_cfg() -> dict[str, Any]:
    p = _cfg_path()
    if p.is_file():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "provider": "openai",
        "model": "",
        "api_key": "",
        "base_url": "",
        "enabled": False,
        "active": False,
    }


def save_cloud_cfg(cfg: dict[str, Any]) -> None:
    _cfg_path().parent.mkdir(parents=True, exist_ok=True)
    _cfg_path().write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def apply_provider_preset(provider: str, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Fill base_url + default model from preset; keep existing api_key."""
    cfg = dict(cfg or load_cloud_cfg())
    provider = (provider or "openai").lower().strip()
    # allow "Label|id" from menu
    if "|" in provider:
        provider = provider.split("|")[-1].strip()
    info = PROVIDERS.get(provider) or PROVIDERS.get("custom") or {}
    cfg["provider"] = provider
    if info.get("base"):
        cfg["base_url"] = info["base"]
    if info.get("default_model") and not cfg.get("model"):
        cfg["model"] = info["default_model"]
    elif info.get("default_model"):
        cfg["model"] = info["default_model"]
    return cfg


def _resolve_key(provider: str, cfg: dict) -> str:
    if cfg.get("api_key"):
        return str(cfg["api_key"]).strip()
    env = PROVIDERS.get(provider, {}).get("env") or ""
    if env:
        return (os.environ.get(env) or "").strip()
    return ""


def is_cloud_active() -> bool:
    cfg = load_cloud_cfg()
    return bool(cfg.get("active") or cfg.get("enabled"))


def test_connection(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Ping provider: list models or tiny completion."""
    cfg = dict(cfg or load_cloud_cfg())
    provider = (cfg.get("provider") or "openai").lower().strip()
    key = _resolve_key(provider, cfg)
    info = PROVIDERS.get(provider) or {}
    if not key and not info.get("no_key"):
        return {"ok": False, "error": "کلید API خالی است", "active": False}
    base = (cfg.get("base_url") or info.get("base") or "").rstrip("/")
    model = cfg.get("model") or info.get("default_model") or "gpt-4o-mini"

    # network check first
    try:
        urllib.request.urlopen(urllib.request.Request("https://www.google.com", method="HEAD"), timeout=4)
    except Exception:
        try:
            urllib.request.urlopen("https://api.openai.com", timeout=4)
        except Exception as e:
            return {"ok": False, "error": f"اینترنت در دسترس نیست: {e}", "active": False}

    try:
        if provider == "gemini":
            r = _gemini(
                [{"role": "user", "content": "Reply with OK only"}],
                key=key, model=model, temperature=0, max_tokens=8,
            )
        elif info.get("api_style") == "anthropic":
            r = _anthropic(
                [{"role": "user", "content": "Reply with OK only"}],
                key=key, model=model, temperature=0, max_tokens=16,
            )
        else:
            if not base:
                return {"ok": False, "error": "آدرس base خالی است", "active": False}
            # prefer models list
            try:
                req = urllib.request.Request(
                    base + "/models",
                    headers={"Authorization": f"Bearer {key}", "User-Agent": "Elf-Ranr/4.86"},
                )
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                r = {"ok": True, "text": "models_ok", "raw": data, "model": model}
            except Exception:
                r = _openai_compatible(
                    [{"role": "user", "content": "Reply with OK only"}],
                    base=base, key=key or "ollama", model=model, temperature=0, max_tokens=8,
                )
        if r.get("ok"):
            cfg["active"] = True
            cfg["enabled"] = True
            save_cloud_cfg(cfg)
            return {"ok": True, "active": True, "provider": provider, "model": model, "preview": (r.get("text") or "")[:200]}
        return {"ok": False, "error": r.get("error") or "failed", "active": False}
    except Exception as e:
        return {"ok": False, "error": str(e), "active": False}


def chat_cloud(
    messages: list[dict[str, str]],
    *,
    provider: str | None = None,
    model: str | None = None,
    temperature: float = 0.7,
    max_tokens: int = 1024,
) -> dict[str, Any]:
    cfg = load_cloud_cfg()
    provider = (provider or cfg.get("provider") or "openai").lower().strip()
    if "|" in provider:
        provider = provider.split("|")[-1].strip()
    info = PROVIDERS.get(provider) or {}
    if provider not in PROVIDERS and not cfg.get("base_url"):
        return {"ok": False, "error": f"unknown provider: {provider}"}
    key = _resolve_key(provider, cfg)
    if not key and not info.get("no_key"):
        return {"ok": False, "error": f"API key missing for {provider} (env or profiles/cloud_api.json)"}

    model = model or cfg.get("model") or info.get("default_model") or "gpt-4o-mini"
    base = (cfg.get("base_url") or info.get("base") or "").rstrip("/")

    try:
        if provider == "gemini":
            return _gemini(messages, key=key, model=model, temperature=temperature, max_tokens=max_tokens)
        if info.get("api_style") == "anthropic":
            return _anthropic(messages, key=key, model=model, temperature=temperature, max_tokens=max_tokens)
        if not base:
            return {"ok": False, "error": "base_url empty", "provider": provider}
        return _openai_compatible(
            messages, base=base, key=key or "local", model=model, temperature=temperature, max_tokens=max_tokens
        )
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", errors="replace")[:1500]
        except Exception:
            pass
        return {"ok": False, "error": f"HTTP {e.code}: {body or e.reason}", "provider": provider}
    except urllib.error.URLError as e:
        return {"ok": False, "error": f"network: {e.reason}", "provider": provider}
    except Exception as e:
        return {"ok": False, "error": str(e), "provider": provider}


def _openai_compatible(messages, *, base, key, model, temperature, max_tokens) -> dict[str, Any]:
    url = base.rstrip("/") + "/chat/completions"
    body = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {key}",
        "User-Agent": "Elf-Ranr-Cloud/4.86",
    }
    # OpenRouter extras
    if "openrouter.ai" in base:
        headers["HTTP-Referer"] = "https://github.com/elf-ranr"
        headers["X-Title"] = "Elf Ranr"
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    text = ""
    try:
        text = data["choices"][0]["message"]["content"]
    except Exception:
        text = json.dumps(data)[:4000]
    return {"ok": True, "text": text, "raw": data, "provider": "openai-compat", "model": model}


def _gemini(messages, *, key, model, temperature, max_tokens) -> dict[str, Any]:
    contents = []
    for m in messages:
        role = "user" if m.get("role") != "assistant" else "model"
        contents.append({"role": role, "parts": [{"text": str(m.get("content") or "")}]})
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    body = json.dumps({
        "contents": contents,
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    text = ""
    try:
        text = data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        text = json.dumps(data)[:4000]
    return {"ok": True, "text": text, "raw": data, "provider": "gemini", "model": model}


def _anthropic(messages, *, key, model, temperature, max_tokens) -> dict[str, Any]:
    system = ""
    msgs = []
    for m in messages:
        role = m.get("role") or "user"
        if role == "system":
            system += str(m.get("content") or "") + "\n"
            continue
        if role not in ("user", "assistant"):
            role = "user"
        msgs.append({"role": role, "content": str(m.get("content") or "")})
    body_obj: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "messages": msgs or [{"role": "user", "content": "hi"}],
    }
    if system.strip():
        body_obj["system"] = system.strip()
    body = json.dumps(body_obj).encode("utf-8")
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        headers={
            "Content-Type": "application/json",
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
            "User-Agent": "Elf-Ranr-Cloud/4.86",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    text = ""
    try:
        parts = data.get("content") or []
        text = "".join(p.get("text") or "" for p in parts if isinstance(p, dict))
    except Exception:
        text = json.dumps(data)[:4000]
    return {"ok": True, "text": text, "raw": data, "provider": "anthropic", "model": model}
