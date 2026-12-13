"""Reproduce the OpenCC evaluation in docs/opencc_evaluation.md.

Usage (from backend/, so `uv run` uses the project environment):
    PYTHONIOENCODING=utf-8 uv run --with opencc-python-reimplemented python ../docs/opencc_eval.py

Reads storage/subtitles/*.srt from the repository root; never writes files.
"""
import difflib
import sys
import time
from pathlib import Path

from opencc import OpenCC

ROOT = Path(__file__).resolve().parent.parent
SUB_DIR = ROOT / "storage" / "subtitles"

TRANSLATED = [
    "3ZVWhFI5bpw.zh-TW.translated.srt",
    "8xd_zdGJXyQ.zh-TW.translated.srt",
    "IAv0Yi5aDGA.zh-TW.translated.srt",
    "WjUafw0p528.zh-TW.translated.srt",
    "lnEpmSAwnkI.zh-TW.translated.srt",
    "mNNs0mKMlF4.zh-TW.translated.srt",
    "msYtbYxUxFY.zh-TW.translated.srt",
]
SIMPLIFIED_SOURCES = [
    "lnEpmSAwnkI.zh-CN.srt",
    "mNNs0mKMlF4.Chinese.srt",
    "3ZVWhFI5bpw.Chinese.srt",
    "WjUafw0p528.zh.whisper.srt",
]
MODES = ["s2t", "s2tw", "s2twp"]
GATE_THRESHOLD = 0.10


def parse_srt(path):
    raw = path.read_text(encoding="utf-8-sig")
    blocks = [b for b in raw.replace("\r\n", "\n").split("\n\n") if b.strip()]
    texts = []
    for block in blocks:
        lines = block.split("\n")
        if len(lines) >= 3:
            texts.append("\n".join(lines[2:]))
    return texts


def diff_chars(a, b):
    """Character-level edit distance (replace/insert/delete), aligned."""
    changed = 0
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            changed += max(i2 - i1, j2 - j1)
    return changed


def analyze(path, converters):
    segments = parse_srt(path)
    row = {"segments": len(segments), "chars": sum(len(s) for s in segments), "modes": {}}
    for mode in MODES:
        cc = converters[mode]
        converted = [cc.convert(s) for s in segments]
        changed = [(s, c) for s, c in zip(segments, converted) if s != c]
        twice = [cc.convert(c) for c in converted]
        row["modes"][mode] = {
            "changed_chars": sum(diff_chars(s, c) for s, c in changed),
            "changed_segments": len(changed),
            "second_pass_segments": sum(1 for a, b in zip(converted, twice) if a != b),
            "samples": changed,
        }
    return row


def gated_convert(segments, s2tw, t2s):
    gated = []
    for segment in segments:
        traditional_ratio = diff_chars(segment, t2s.convert(segment)) / max(len(segment), 1)
        gated.append(s2tw.convert(segment) if traditional_ratio < GATE_THRESHOLD else segment)
    return gated


def print_table(title, files, converters, t2s):
    print(f"\n### {title}\n")
    print("| 檔案 | 段 | 字元 | s2t 字/段 | s2tw 字/段 | s2twp 字/段 | gate s2tw 字/段 | 二次轉換段 |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for name in files:
        path = SUB_DIR / name
        if not path.exists():
            print(f"| `{name}` | - | - | 缺檔 | 缺檔 | 缺檔 | 缺檔 | - |")
            continue
        row = analyze(path, converters)
        segments = parse_srt(path)
        gated = gated_convert(segments, converters["s2tw"], t2s)
        gate_changed = [(s, g) for s, g in zip(segments, gated) if s != g]
        m = row["modes"]
        print(
            f"| `{name}` | {row['segments']} | {row['chars']} | "
            f"{m['s2t']['changed_chars']}/{m['s2t']['changed_segments']} | "
            f"{m['s2tw']['changed_chars']}/{m['s2tw']['changed_segments']} | "
            f"{m['s2twp']['changed_chars']}/{m['s2twp']['changed_segments']} | "
            f"{sum(diff_chars(s, g) for s, g in gate_changed)}/{len(gate_changed)} | "
            f"{m['s2tw']['second_pass_segments']} |"
        )


def print_samples(title, converters, files, mode, limit=6):
    print(f"\n### {title}\n")
    shown = 0
    for name in files:
        path = SUB_DIR / name
        if not path.exists():
            continue
        for before, after in analyze(path, converters)["modes"][mode]["samples"]:
            print(f"- `{name}`")
            print(f"  - 原文：{before}")
            print(f"  - 轉換：{after}")
            shown += 1
            if shown >= limit:
                return


def main():
    started = time.perf_counter()
    converters = {mode: OpenCC(mode) for mode in MODES}
    t2s = OpenCC("t2s")
    init_ms = (time.perf_counter() - started) * 1000

    print(f"OpenCC init: {init_ms:.0f} ms")
    print_table("已繁體譯文（L2 對象）", TRANSLATED, converters, t2s)
    print_table("簡體／混合來源（L3 對象）", SIMPLIFIED_SOURCES, converters, t2s)
    print_samples("s2tw 在簡體來源的修正樣本", converters, SIMPLIFIED_SOURCES, "s2tw")
    print_samples("s2t 在已繁體譯文的過度轉換樣本", converters, TRANSLATED, "s2t")
    print_samples("s2twp 在已繁體譯文的詞彙改寫樣本", converters, TRANSLATED, "s2twp")

    print("\n### 診斷句\n")
    print("| 原文 | s2t | s2tw | s2twp |")
    print("|---|---|---|---|")
    for text in [
        "头发", "皇后", "公里", "面板", "核准", "明了", "系统", "通过",
        "参数", "文件", "支持", "一台电脑", "台湾", "側欄和面板",
    ]:
        print(
            f"| {text} | {converters['s2t'].convert(text)} | "
            f"{converters['s2tw'].convert(text)} | {converters['s2twp'].convert(text)} |"
        )

    sample = "這是一個測試句子，包含繁體中文與一些專有名詞 Herdr 和 Claude Code。" * 20
    bulk_started = time.perf_counter()
    for _ in range(100):
        converters["s2tw"].convert(sample)
    bulk_ms = (time.perf_counter() - bulk_started) * 1000
    print(f"\n吞吐量：{len(sample)} 字 × 100 次 = {bulk_ms:.0f} ms（s2tw）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
