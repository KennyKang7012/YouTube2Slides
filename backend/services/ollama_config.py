"""Shared Ollama configuration helpers.

Ollama Cloud models are proxied through the local Ollama daemon and use the
``:cloud`` suffix. These helpers keep model filtering and resolution identical
for outline generation and subtitle translation.
"""
import os
from typing import Iterable, List, Optional

_TRUTHY = {"1", "true", "yes", "on"}


def cloud_only_enabled() -> bool:
    """Return True when OLLAMA_CLOUD_ONLY is enabled."""
    value = os.getenv("OLLAMA_CLOUD_ONLY")
    if value is None:
        return False
    return value.strip().lower() in _TRUTHY


def default_model() -> Optional[str]:
    """Return OLLAMA_DEFAULT_MODEL when configured."""
    value = (os.getenv("OLLAMA_DEFAULT_MODEL") or "").strip()
    return value or None


def is_cloud_model(name: str) -> bool:
    """Cloud tags include both ``:cloud`` and variants like ``:31b-cloud``."""
    value = (name or "").strip().lower()
    if ":" not in value:
        return False
    tag = value.rsplit(":", 1)[1]
    return "cloud" in tag


def is_embedding_model(name: str) -> bool:
    return "embed" in (name or "").strip().lower()


def filter_models(models: Iterable[dict]) -> List[dict]:
    """Keep generation-capable models allowed by the current policy.

    Embedding models are always excluded: this list feeds translation and
    outline generation, not vector search.
    """
    filtered = []
    cloud_only = cloud_only_enabled()
    for model in models:
        name = (model.get("name") or "").strip()
        if not name or is_embedding_model(name):
            continue
        if cloud_only and not is_cloud_model(name):
            continue
        filtered.append(model)
    return filtered


def resolve_model(requested: Optional[str]) -> str:
    """Resolve the Ollama model for a request.

    Precedence: request/UI model > OLLAMA_DEFAULT_MODEL. There is intentionally
    no hardcoded local fallback, so an unconfigured deployment fails with a
    clear message instead of sending an unknown model to Ollama.
    """
    model = (requested or "").strip() or default_model()
    if not model:
        raise ValueError(
            "No Ollama model specified. Pass ai_model or set "
            "OLLAMA_DEFAULT_MODEL in backend/.env."
        )
    if is_embedding_model(model):
        raise ValueError(
            f"Ollama model '{model}' is an embedding model and cannot generate text."
        )
    if cloud_only_enabled() and not is_cloud_model(model):
        raise ValueError(
            f"OLLAMA_CLOUD_ONLY=true, but '{model}' is not a cloud model "
            "(tag must contain 'cloud')."
        )
    return model
