"""Ollama 大綱的 token 預算：思考模型會把 thinking tokens 計入 num_predict。"""
import services.ai_outline as ai_outline_module
from services.ai_outline import AIOutlineService, AIProvider


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self._payload


def test_ollama_outline_reserves_tokens_for_thinking_models(monkeypatch):
    captured = {}

    def fake_post(url, json, timeout):
        captured["url"] = url
        captured["payload"] = json
        return FakeResponse({"response": "### 1. 影片摘要\n完整大綱", "eval_count": 3187})

    monkeypatch.setattr(ai_outline_module.requests, "post", fake_post)

    result = AIOutlineService().generate_outline(
        video_title="title",
        video_description="description",
        subtitles=["第一段", "第二段"],
        provider=AIProvider.OLLAMA,
        model="glm-5.2:cloud",
    )

    assert captured["payload"]["model"] == "glm-5.2:cloud"
    # glm-5.2 這類 thinking 模型的 eval_count 包含思考 tokens；
    # 2000 會在大綱寫完前被思考用完（實測 response 在 465 字截斷）。
    assert captured["payload"]["options"]["num_predict"] >= 8000
    assert result["outline"].startswith("### 1. 影片摘要")
    assert result["provider"] == "ollama"
