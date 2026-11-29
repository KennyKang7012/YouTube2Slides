"""Shared OpenAI Responses API configuration."""
import os

DEFAULT_OPENAI_MODEL = "gpt-6-sol"
DEFAULT_REASONING_EFFORT = "medium"
VALID_REASONING_EFFORTS = ("none", "low", "medium", "high", "xhigh", "max")


def default_openai_model() -> str:
    """Model used when the request/UI leaves the model empty."""
    return (os.getenv("OPENAI_DEFAULT_MODEL") or DEFAULT_OPENAI_MODEL).strip()


def default_reasoning_effort() -> str:
    """Effort used when the request/UI leaves the effort empty."""
    effort = (os.getenv("OPENAI_REASONING_EFFORT") or DEFAULT_REASONING_EFFORT).strip().lower()
    if effort not in VALID_REASONING_EFFORTS:
        print(
            f"[OpenAI] Invalid OPENAI_REASONING_EFFORT='{effort}', "
            f"falling back to '{DEFAULT_REASONING_EFFORT}'"
        )
        return DEFAULT_REASONING_EFFORT
    return effort


def normalize_reasoning_effort(value, default: str = None) -> str:
    """Normalize an enum/string effort and reject unsupported values early."""
    effort = getattr(value, "value", value)
    effort = (effort or default or default_reasoning_effort()).strip().lower()
    if effort not in VALID_REASONING_EFFORTS:
        raise ValueError(
            f"Unsupported reasoning effort '{effort}'. "
            f"Expected one of: {', '.join(VALID_REASONING_EFFORTS)}."
        )
    return effort
