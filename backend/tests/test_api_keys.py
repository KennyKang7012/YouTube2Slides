"""API key 形狀檢查（#9）。

`.env.example` 的佔位字串（`your_openai_api_key_here` 等）曾被當成「已設定」，
導致 `/api/ai-providers` 與 UI 顯示可用 provider，實際呼叫卻失敗。

取捨：只排除明顯的佔位字串，**不強制檢查 provider 前綴**——自架的
OpenAI 相容 gateway 常用 `local-...` 這類自訂 key，硬性要求 `sk-` 會誤判。
"""
import pytest

import app as app_module
from services.ai_keys import is_configured_key, is_placeholder_key
from services.ai_outline import AIOutlineService


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "your_openai_api_key_here",
        "your_anthropic_api_key_here",
        "your_gemini_api_key_here",
        "your_groq_api_key_here",
        "sk-xxx",
        "xxxxxxx",
        "changeme",
        "CHANGEME",
        "REPLACE_ME",
        "placeholder",
        "<your-key>",
        "sk-example-key",
    ],
)
def test_placeholders_are_not_configured(value):
    assert is_placeholder_key(value) is True
    assert is_configured_key(value, "openai") is False


@pytest.mark.parametrize(
    "value, provider",
    [
        ("sk-proj-abcdef1234567890abcdef", "openai"),
        ("sk-ant-api03-abcdef123456", "claude"),
        ("AIzaSyD-abcdef1234567890", "gemini"),
        ("gsk_abcdef1234567890", "groq"),
        # 自架 gateway 的自訂 key：沒有標準前綴，但不像佔位字串
        ("local-gateway-token-123", "openai"),
    ],
)
def test_real_looking_keys_are_configured(value, provider):
    assert is_placeholder_key(value) is False
    assert is_configured_key(value, provider) is True


def test_available_providers_ignores_placeholder_keys(monkeypatch):
    service = AIOutlineService()
    monkeypatch.setattr(service, "openai_api_key", "sk-proj-abcdef1234567890abcdef")
    monkeypatch.setattr(service, "claude_api_key", "your_anthropic_api_key_here")
    monkeypatch.setattr(service, "gemini_api_key", "AIzaSyD-abcdef1234567890")
    monkeypatch.setattr(service, "get_ollama_models", lambda: [])

    assert service.get_available_providers() == ["openai", "gemini"]


def test_available_providers_all_placeholders(monkeypatch):
    service = AIOutlineService()
    monkeypatch.setattr(service, "openai_api_key", "your_openai_api_key_here")
    monkeypatch.setattr(service, "claude_api_key", "your_anthropic_api_key_here")
    monkeypatch.setattr(service, "gemini_api_key", "your_gemini_api_key_here")
    monkeypatch.setattr(service, "get_ollama_models", lambda: [])

    assert service.get_available_providers() == []


def test_available_providers_includes_ollama_when_models_exist(monkeypatch):
    service = AIOutlineService()
    for attr in ("openai_api_key", "claude_api_key", "gemini_api_key"):
        monkeypatch.setattr(service, attr, None)
    monkeypatch.setattr(service, "get_ollama_models", lambda: [{"name": "qwen3:cloud"}])

    assert service.get_available_providers() == ["ollama"]
