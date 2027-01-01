"""Safe, read-only local installation diagnostics. Never expose credentials."""
from __future__ import annotations

import importlib.util
from importlib.machinery import PathFinder
import os
from pathlib import Path
import shutil
import stat
import sys
import urllib.error
from typing import Any

from runtime_check import runtime_details
from enhancements import (EnhancementError, local_ollama_json, ollama_settings,
                          speaker_backend, speaker_cache_dir, translation_backend, translation_profile)


# The recognizer and all of Faster Whisper's declared runtime dependencies.
# File discovery is not a native import, model or inference verification.
CORE_SPEECH_MODULES = ("faster_whisper", "av", "ctranslate2", "onnxruntime",
                       "tokenizers", "huggingface_hub", "tqdm")


def _module_available(name: str) -> bool:
    """Check discoverable package files, not successful imports or inference."""
    try:
        # util.find_spec on a dotted name imports its parent. In particular,
        # an incomplete optional pyannote installation can execute package
        # initialization (or crash the entire diagnostics endpoint). Walk the
        # declared search locations without importing any package instead.
        first, *children = name.split(".")
        spec = importlib.util.find_spec(first)
        for child in children:
            locations = getattr(spec, "submodule_search_locations", None)
            if locations is None:
                return False
            # Only presence matters here. Use the leaf name with an explicit
            # search path so namespace discovery does not require a parent in
            # sys.modules. No loader is executed.
            spec = PathFinder.find_spec(child, list(locations))
        # A namespace is valid as an intermediate parent (e.g. pyannote),
        # but every requested runtime leaf is a concrete module/package.
        # Orphaned namespace directories have no origin even after import.
        # Do not let these suppress the missing-dependency setup warnings.
        return spec is not None and getattr(spec, "origin", None) is not None
    except (ImportError, ModuleNotFoundError, ValueError, OSError):
        return False


def _validate_cache_directory(path: Path) -> None:
    """Reject blocked directory paths without creating or changing files.

    A missing directory is normal before first use. Check its nearest
    existing ancestor, distinguishing absent paths from dangling symlinks.
    This is a structural check, not a guarantee of future write access.
    """
    candidate = path.absolute()
    while True:
        try:
            info = candidate.stat()
        except FileNotFoundError:
            try:
                candidate.lstat()
            except FileNotFoundError:
                if candidate.parent == candidate:
                    raise ValueError("Missing cache filesystem root.") from None
                candidate = candidate.parent
                continue
            raise ValueError("Cache path contains an unresolved filesystem entry.") from None
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("Cache path is not a directory.")
        return


class _InvalidSpeakerCache(ValueError):
    """An existing required entry is structurally unusable."""


def _speaker_cache_files_present(cache: Path) -> bool:
    files = ("hyperparams.yaml", "embedding_model.ckpt", "classifier.ckpt",
             "mean_var_norm_emb.ckpt", "label_encoder.ckpt")
    complete = True
    for name in files:
        path = cache / name
        try:
            info = path.stat()
        except FileNotFoundError:
            try:
                path.lstat()
            except FileNotFoundError:
                complete = False
                continue
            raise _InvalidSpeakerCache from None
        if not stat.S_ISREG(info.st_mode) or info.st_size <= 0:
            raise _InvalidSpeakerCache
    return complete


def report() -> dict[str, Any]:
    libraries = {name: _module_available(name)
                 for name in ("fastapi", "uvicorn", *CORE_SPEECH_MODULES, "yt_dlp",
                              "youtube_transcript_api", "sentencepiece", "curl_cffi")}
    missing_core_speech = [name for name in CORE_SPEECH_MODULES if not libraries[name]]
    # pyannote.core alone cannot run the optional audio diarization pipeline.
    libraries["pyannote"] = _module_available("pyannote.audio")
    for name in ("speechbrain", "torch", "torchaudio", "scipy"):
        libraries[name] = _module_available(name)
    ffmpeg = shutil.which("ffmpeg") is not None
    js = runtime_details()
    summary_model = os.getenv("LINKSCRIBE_OLLAMA_MODEL", "qwen3:4b").strip()
    ollama: dict[str, Any] = {
        "available": False, "model_available": False, "model_configured": summary_model,
        "translation_model_available": False,
        "translation_model_configured": os.getenv("LINKSCRIBE_TRANSLATION_MODEL", summary_model).strip(),
        "translation_profile": None,
    }
    selected: dict[str, str] = {}
    translation: dict[str, Any] = {"backend": None, "dependencies_available": False}
    try:
        translation["backend"] = translation_backend()
        if translation["backend"] == "marian":
            import marian_translation
            translation["dependencies_available"] = libraries["ctranslate2"] and libraries["sentencepiece"]
            try:
                # Validate the configured root separately: cache_status treats
                # an invalid root as an ordinary missing model manifest.
                _validate_cache_directory(marian_translation.cache_root())
                translation.update(marian_translation.cache_status())
            except (marian_translation.TranslationError, RuntimeError, OSError, ValueError):
                translation["error"] = "Check LINKSCRIBE_TRANSLATION_CACHE: use a valid accessible local folder."
    except (EnhancementError, ValueError) as exc:
        translation["error"] = str(exc)
    tasks = ("summary", "translation") if translation["backend"] == "ollama" else ("summary",)
    for task in tasks:
        field = "model_configured" if task == "summary" else "translation_model_configured"
        try:
            _url, selected[task] = ollama_settings(task=task)
            ollama[field] = selected[task]
            if task == "translation":
                ollama["translation_profile"] = translation_profile()
        except EnhancementError as exc:
            selected.pop(task, None)
            ollama[f"{task}_error"] = str(exc)
            if task == "summary":
                ollama["error"] = str(exc)  # Retain the existing summary diagnostic field.
    try:
        data = local_ollama_json("/api/tags")
        if not isinstance(data, dict) or not isinstance(data.get("models"), list):
            raise EnhancementError("Ollama returned an invalid model list.")
        models = {item[key] for item in data["models"] if isinstance(item, dict)
                  for key in ("name", "model") if isinstance(item.get(key), str)}
        ollama["available"] = True
        for task, model in selected.items():
            canonical_model = model if ":" in model.rsplit("/", 1)[-1] else model + ":latest"
            field = "model_available" if task == "summary" else "translation_model_available"
            ollama[field] = model in models or canonical_model in models
    except EnhancementError as exc:
        ollama["error"] = str(exc)
    except (OSError, ValueError, TypeError, KeyError, urllib.error.URLError):
        pass
    if translation["backend"] == "ollama":
        translation.update({"model_configured": ollama["translation_model_configured"],
                            "model_available": ollama["translation_model_available"],
                            "service_available": ollama["available"], "dependencies_available": True})
    speaker_details: dict[str, Any] = {"backend": None, "dependencies_available": False,
                                    "model_cache_files_present": False, "inference_verified": False}
    speaker_ready = False
    try:
        backend = speaker_backend()
        speaker_details["backend"] = backend
        if backend == "speechbrain":
            from diarization import MODEL_ID, MODEL_REVISION
            needed = ("speechbrain", "torch", "torchaudio", "scipy")
            dependencies_ready = not missing_core_speech and all(libraries[name] for name in needed)
            speaker_details.update({"dependencies_available": dependencies_ready, "token_required": False,
                                    "model": MODEL_ID, "revision": MODEL_REVISION})
            try:
                cache = speaker_cache_dir()
                _validate_cache_directory(cache)
                speaker_details["model_cache_files_present"] = _speaker_cache_files_present(cache)
            except _InvalidSpeakerCache:
                speaker_details["error"] = ("Check LINKSCRIBE_SPEAKER_CACHE: a required speaker model entry is "
                                            "empty, not a regular file, or has a missing target. Use an intact local cache.")
            except (EnhancementError, RuntimeError, OSError, ValueError):
                speaker_details["error"] = "Check LINKSCRIBE_SPEAKER_CACHE: use a valid accessible local cache directory."
            else:
                speaker_ready = dependencies_ready
        else:
            dependencies_ready = not missing_core_speech and libraries["pyannote"] and ffmpeg
            speaker_ready = dependencies_ready and bool(os.getenv("HF_TOKEN", "").strip())
            speaker_details.update({"dependencies_available": dependencies_ready, "token_required": True,
                                    "model": "pyannote/speaker-diarization-community-1", "revision": None})
    except EnhancementError as exc:
        speaker_details["error"] = str(exc)
    warnings: list[str] = []
    if missing_core_speech:
        warnings.append("Install the core speech packages from requirements.txt. Missing modules: "
                        + ", ".join(missing_core_speech) + ".")
    if not libraries["yt_dlp"]:
        warnings.append("The video downloader is missing. Install requirements.txt for link audio transcription.")
    if not libraries["youtube_transcript_api"]:
        warnings.append("The caption reader is missing. Install requirements.txt for YouTube caption transcription.")
    if not libraries["curl_cffi"]:
        warnings.append("The public-video download transport is missing. Install requirements.txt to enable the supported Dailymotion transport.")
    if not js["supported"]:
        warnings.append("Deno 2.3+ or a security-patched Node.js is recommended for some YouTube videos.")
    if not ffmpeg:
        warnings.append("FFmpeg is recommended for model and media compatibility.")
    if not ollama["available"]:
        warnings.append("Ollama is optional; summaries need a local Ollama model."
                        if translation["backend"] == "marian" else
                        "Ollama is optional; translation and summaries need a local Ollama model.")
    if "error" in translation:
        warnings.append("Translation: " + translation["error"])
    elif translation["backend"] == "marian":
        if not translation["dependencies_available"]:
            warnings.append("Install requirements.txt for the dedicated local English/Greek translator.")
        elif not all(translation["pairs_cached"].values()):
            warnings.append("The dedicated translator downloads its public model on first use (about 879 MB per direction, about 250 MB after setup). Preload with `python -m marian_translation --pair both`.")
    for task in ("summary", "translation"):
        if f"{task}_error" in ollama:
            warnings.append(f"{task.title()}: {ollama[f'{task}_error']}")
    if ollama["available"]:
        missing = [task for task in selected if not ollama[
            "model_available" if task == "summary" else "translation_model_available"]]
        if len(missing) == 2 and selected["summary"] == selected["translation"]:
            warnings.append(f"The selected Ollama model is missing. Run `ollama pull {selected['summary']}`.")
        else:
            for task in missing:
                warnings.append(f"The {task} model is missing. Run `ollama pull {selected[task]}`.")
    if "error" in speaker_details:
        warnings.append(speaker_details["error"])
    elif not speaker_ready:
        warnings.append("Speaker labeling is optional; install requirements-speakers-free.txt for the public CPU backend without a token."
                        if speaker_details["backend"] == "speechbrain" else
                        "The selected pyannote speaker backend requires pyannote, FFmpeg and authorized model access with HF_TOKEN.")
    elif speaker_details["backend"] == "speechbrain" and not speaker_details["model_cache_files_present"]:
        warnings.append("Speaker dependencies are configured; the pinned public model will download on first use. No access token is needed.")
    return {
        "app": "LinkScribe", "version": "0.3.0", "python": ".".join(map(str, sys.version_info[:3])),
        "libraries": libraries, "ffmpeg_available": ffmpeg,
        "js_runtime": js, "ollama": ollama, "translation": translation, "speakers_configured": speaker_ready,
        "speakers": speaker_details,
        "warnings": warnings,
    }
