"""Setup remains usable when individual local features cannot start."""
import json

import pytest

import diagnostics


@pytest.fixture(autouse=True)
def controlled_setup(monkeypatch):
    monkeypatch.setenv("LINKSCRIBE_SPEAKER_BACKEND", "speechbrain")
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "ollama")
    monkeypatch.setenv("LINKSCRIBE_OLLAMA_MODEL", "qwen3:4b")
    monkeypatch.delenv("LINKSCRIBE_TRANSLATION_MODEL", raising=False)
    monkeypatch.delenv("LINKSCRIBE_SPEAKER_CACHE", raising=False)
    monkeypatch.delenv("LINKSCRIBE_TRANSLATION_CACHE", raising=False)
    monkeypatch.setattr(diagnostics, "runtime_details", lambda: {"supported": True})
    monkeypatch.setattr(diagnostics, "local_ollama_json", lambda *_: {"models": [{"name": "qwen3:4b"}]})
    monkeypatch.setattr(diagnostics, "_module_available", lambda name: True)


@pytest.mark.parametrize("missing, phrase", [
    ("yt_dlp", "video downloader"),
    ("youtube_transcript_api", "caption reader"),
    ("ctranslate2", "core speech packages"),
])
def test_missing_required_package_warns(monkeypatch, missing, phrase):
    monkeypatch.setattr(diagnostics, "_module_available", lambda name: name != missing)
    result = diagnostics.report()
    assert result["libraries"][missing] is False
    assert any(phrase in warning.lower() and "requirements.txt" in warning for warning in result["warnings"])
    assert result["ollama"]["model_available"]


def test_present_packages_do_not_raise_missing_warnings():
    result = diagnostics.report()
    assert not any(phrase in warning.lower() for warning in result["warnings"]
                   for phrase in ("video downloader", "caption reader", "core speech packages"))


@pytest.mark.parametrize("cache", ["", "x" * 1001, "~linkscribe_nonexistent_test_account_389817/cache"])
def test_invalid_speaker_cache_not_configured(monkeypatch, cache):
    monkeypatch.setenv("LINKSCRIBE_SPEAKER_CACHE", cache)
    result = diagnostics.report()
    assert result["speakers_configured"] is False
    assert result["speakers"]["dependencies_available"] is True
    assert result["speakers"]["inference_verified"] is False
    assert "LINKSCRIBE_SPEAKER_CACHE" in result["speakers"]["error"]
    assert result["ollama"]["model_available"] is True
    if cache:
        assert cache not in json.dumps(result)


def test_unreadable_speaker_cache_keeps_report(monkeypatch):
    monkeypatch.setattr(diagnostics, "speaker_cache_dir", lambda: (_ for _ in ()).throw(PermissionError("private path")))
    result = diagnostics.report()
    assert result["speakers_configured"] is False
    assert "LINKSCRIBE_SPEAKER_CACHE" in result["speakers"]["error"]
    assert "private path" not in json.dumps(result)


def test_unresolvable_marian_cache_keeps_summary_readiness(monkeypatch):
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "marian")
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_CACHE", "~linkscribe_nonexistent_test_account_389817/cache")
    result = diagnostics.report()
    assert result["translation"]["backend"] == "marian"
    assert "LINKSCRIBE_TRANSLATION_CACHE" in result["translation"]["error"]
    assert result["ollama"]["model_available"] is True
    assert "linkscribe_nonexistent_test_account" not in json.dumps(result)


def test_missing_speech_engine_does_not_claim_speaker_readiness(monkeypatch):
    monkeypatch.setattr(diagnostics, "_module_available", lambda name: name != "ctranslate2")
    result = diagnostics.report()
    assert result["speakers_configured"] is False
    assert result["speakers"]["dependencies_available"] is False


def test_valid_empty_speaker_cache_remains_configured(monkeypatch, tmp_path):
    monkeypatch.setenv("LINKSCRIBE_SPEAKER_CACHE", str(tmp_path))
    result = diagnostics.report()
    assert result["speakers_configured"] is True
    assert result["speakers"]["model_cache_files_present"] is False
    assert result["speakers"]["inference_verified"] is False
    assert "error" not in result["speakers"]


def test_blank_marian_cache_is_configuration_error(monkeypatch):
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "marian")
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_CACHE", "")
    result = diagnostics.report()
    assert "LINKSCRIBE_TRANSLATION_CACHE" in result["translation"]["error"]
    assert result["translation"]["dependencies_available"] is True
    assert result["ollama"]["model_available"] is True


def test_valid_empty_marian_cache_remains_downloadable(monkeypatch, tmp_path):
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_BACKEND", "marian")
    monkeypatch.setenv("LINKSCRIBE_TRANSLATION_CACHE", str(tmp_path))
    result = diagnostics.report()
    assert result["translation"]["pairs_cached"] == {"en-el": False, "el-en": False}
    assert "error" not in result["translation"]


def test_gated_speaker_backend_still_requires_token(monkeypatch):
    monkeypatch.setenv("LINKSCRIBE_SPEAKER_BACKEND", "pyannote")
    monkeypatch.delenv("HF_TOKEN", raising=False)
    monkeypatch.setattr(diagnostics.shutil, "which", lambda name: "/bin/ffmpeg")
    result = diagnostics.report()
    assert result["speakers_configured"] is False
    assert result["speakers"]["token_required"] is True
