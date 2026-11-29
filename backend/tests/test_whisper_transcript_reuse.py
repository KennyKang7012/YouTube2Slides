"""舊命名 Whisper 字幕沿用的單元測試。

檔名改為 `{video}.zh.srt` 之後，舊的 `{video}.Chinese.srt` 不能因為命名不同
就被丟掉重轉（Whisper 要付費、要等）。但 `.en.srt` 這類代碼形式無法分辨是
YouTube 字幕還是 Whisper 產物，因此不自動沿用。
"""
import app as app_module


def write_srt(tmp_path, name: str) -> None:
    (tmp_path / name).write_text(
        "1\n00:00:00,000 --> 00:00:01,000\nhello\n\n", encoding="utf-8"
    )


def find(tmp_path):
    return app_module.find_legacy_whisper_transcript("vid00000000")


def test_reuses_language_name_transcript(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    write_srt(tmp_path, "vid00000000.Chinese.srt")

    found = find(tmp_path)

    assert found is not None
    language, path = found
    assert language == "zh"
    assert path.name == "vid00000000.Chinese.srt"


def test_reuses_lowercase_language_name(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    write_srt(tmp_path, "vid00000000.english.srt")

    language, path = find(tmp_path)

    assert language == "en"
    assert path.name == "vid00000000.english.srt"


def test_ignores_code_form_filenames(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    write_srt(tmp_path, "vid00000000.en.srt")
    write_srt(tmp_path, "vid00000000.zh-Hant.srt")

    assert find(tmp_path) is None


def test_ignores_optimized_and_translated_files(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    write_srt(tmp_path, "vid00000000.Chinese.optimized.srt")
    write_srt(tmp_path, "vid00000000.Chinese.translated.srt")

    assert find(tmp_path) is None


def test_returns_none_when_no_transcript(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    assert find(tmp_path) is None


def test_multiple_candidates_are_deterministic(tmp_path, monkeypatch):
    # 注意：Windows/NTFS 大小寫不敏感，`Chinese.srt` 與 `chinese.srt` 是同一個檔案，
    # 所以用兩個真正不同的名稱（都正規化成 zh）。
    monkeypatch.setattr(app_module, "SUBTITLE_DIR", tmp_path)
    write_srt(tmp_path, "vid00000000.mandarin.srt")
    write_srt(tmp_path, "vid00000000.chinese.srt")

    language, path = find(tmp_path)

    assert language == "zh"
    assert path.name == "vid00000000.chinese.srt"  # 依檔名排序取第一個，結果穩定
