"""Whisper 中文輸出繁化（L3）。

只處理 `zh`（含 `zh-TW`／`zh-Hant`）。逐段 gate：先用 `t2s` 估算該段「傳統字
比例」，低於 10% 才視為簡體／偏簡體並套 `s2tw`。已繁體或人工修正過的段落維持
原樣，避免 OpenCC 的切詞誤改（`核准→覈准`、`和面板→和麵板`、`了→瞭`）。

實測與取捨見 `docs/opencc_evaluation.md`。
"""
import difflib
import threading
from pathlib import Path
from typing import Tuple

from opencc import OpenCC

TRADITIONAL_GATE_THRESHOLD = 0.10

_converters = None
_converters_lock = threading.Lock()


def _get_converters() -> Tuple[OpenCC, OpenCC]:
    """Lazy-load OpenCC dictionaries so non-Chinese videos do not pay the cost."""
    global _converters
    if _converters is None:
        with _converters_lock:
            if _converters is None:
                _converters = (OpenCC("s2tw"), OpenCC("t2s"))
    return _converters


def is_chinese_language(language: str) -> bool:
    """Whisper uses `zh`; accept `zh-TW`／`zh-Hant` for direct callers."""
    return (language or "").lower().split("-")[0] == "zh"


def _changed_chars(a: str, b: str) -> int:
    changed = 0
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            changed += max(i2 - i1, j2 - j1)
    return changed


def convert_text(text: str) -> str:
    """Convert one segment to Traditional if it looks simplified enough."""
    s2tw, t2s = _get_converters()
    traditional_ratio = _changed_chars(text, t2s.convert(text)) / max(len(text), 1)
    if traditional_ratio >= TRADITIONAL_GATE_THRESHOLD:
        return text
    return s2tw.convert(text)


def convert_srt_file(source: Path, destination: Path) -> int:
    """Write an s2tw-converted copy of an SRT; return the changed segment count.

    Timings and the original file are left untouched. Derived files are always
    regenerated from the current source so manual revisions propagate.
    """
    raw = source.read_text(encoding="utf-8-sig")
    blocks = [block for block in raw.replace("\r\n", "\n").split("\n\n") if block.strip()]
    out_blocks = []
    changed = 0
    for block in blocks:
        lines = block.split("\n")
        if len(lines) < 3:
            out_blocks.append(block)
            continue
        text = "\n".join(lines[2:])
        converted = convert_text(text)
        if converted != text:
            changed += 1
        out_blocks.append("\n".join(lines[:2] + converted.split("\n")))
    destination.write_text("\n\n".join(out_blocks) + "\n", encoding="utf-8")
    return changed
