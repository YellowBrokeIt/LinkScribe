"""Local English/Greek translation with pinned public OPUS-MT models.

Model setup downloads only fixed model archives, never transcript text. Original
Marian weights are converted locally to CTranslate2 int8. The model publisher's
license and attribution remain beside the converted files.
"""
from __future__ import annotations

import argparse
from collections import Counter
from functools import lru_cache
import gc
import hashlib
import http.client
import importlib.metadata
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import threading
import time
from typing import Any
import urllib.request
import zipfile


class TranslationError(Exception):
    """A local translator/setup error that can be shown to the user."""


MODEL_SPECS = {
    "en-el": {
        "repository": "Helsinki-NLP/opus-mt-tc-big-en-el",
        "revision": "bb9aa4d8929451dd2396f399f7aa184c788d565b",
        "url": "https://object.pouta.csc.fi/Tatoeba-MT-models/eng-ell/opusTCv20210807+bt_transformer-big_2022-03-13.zip",
        "archive_bytes": 878914486,
        "archive_sha256": "7e72c7407c86b68582571ba45ec77799b54ffd3bc5b3ffb8cbbf92d0644c7829",
    },
    "el-en": {
        "repository": "Helsinki-NLP/opus-mt-tc-big-el-en",
        "revision": "a69108562775c6727edf3540346f9d8900b73634",
        "url": "https://object.pouta.csc.fi/Tatoeba-MT-models/ell-eng/opusTCv20210807+bt_transformer-big_2022-02-25.zip",
        "archive_bytes": 878830047,
        "archive_sha256": "7f44ee3eddd632b1934bedbae79ad7ba2650fb932803a098234da3a76ccd4f47",
    },
}
WEIGHTS_NAME = "opusTCv20210807+bt.spm32k-spm32k.transformer-big.model1.npz.best-perplexity.npz"
VOCAB_NAME = "opusTCv20210807+bt.spm32k-spm32k.vocab.yml"
EXTRACT_FILES = {WEIGHTS_NAME, VOCAB_NAME, "source.spm", "target.spm", "LICENSE", "README.md"}
RUNTIME_FILES = {"model.bin", "config.json", "shared_vocabulary.json", "source.spm", "target.spm", "LICENSE", "README.md"}
MAX_SOURCE_TOKENS = 128
MAX_TARGET_TOKENS = 1024
MAX_OUTPUT_BYTES = 16384
MAX_BATCH_ITEMS = 8
_setup_lock = threading.Lock()


def cache_root() -> Path:
    value = os.getenv("LINKSCRIBE_TRANSLATION_CACHE")
    if value is not None and (not value.strip() or len(value) > 1000):
        raise TranslationError("Set LINKSCRIBE_TRANSLATION_CACHE to a valid local folder.")
    return Path(value).expanduser() if value else Path(__file__).resolve().parent / "data/models/translation"


def _pair(source: str, target: str) -> str:
    pair = f"{source}-{target}"
    if pair not in MODEL_SPECS:
        raise TranslationError("The dedicated local translator supports English to Greek and Greek to English. Choose the source language or select the Ollama translation backend for another language.")
    return pair


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(4 * 1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _unique_manifest_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate manifest key")
        result[key] = value
    return result


def _read_manifest(directory: Path, pair: str, *, verify_files: bool) -> dict[str, Any]:
    try:
        if (directory / "manifest.json").stat().st_size > 65536:
            raise ValueError("Manifest is too large")
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"),
                              object_pairs_hook=_unique_manifest_object)
        if (not isinstance(manifest, dict) or manifest["format"] != "linkscribe-marian-v1"
                or manifest["pair"] != pair
                or manifest["source"] != MODEL_SPECS[pair]
                or manifest["quantization"] != "int8"
                or not isinstance(manifest["files"], dict)
                or set(manifest["files"]) != RUNTIME_FILES):
            raise ValueError("Model identity mismatch")
        for name, info in manifest["files"].items():
            if (not isinstance(info, dict) or type(info.get("bytes")) is not int
                    or info["bytes"] < 0 or not isinstance(info.get("sha256"), str)
                    or not re.fullmatch(r"[0-9a-f]{64}", info["sha256"])):
                raise ValueError("Invalid model file metadata")
            path = directory / name
            if path.is_symlink() or not path.is_file() or path.stat().st_size != info["bytes"]:
                raise ValueError("Model file size mismatch")
            if verify_files and _sha256(path) != info["sha256"]:
                raise ValueError("Model file checksum mismatch")
        return manifest
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        raise TranslationError(f"The cached {pair} translator is incomplete or damaged. Run `python -m marian_translation --pair {pair} --repair` to rebuild this model cache.") from exc


def cache_status() -> dict[str, Any]:
    """Inspect local manifests/sizes without importing ML packages or networking."""
    pairs = {}
    for pair in MODEL_SPECS:
        try:
            _read_manifest(cache_root() / pair, pair, verify_files=False)
            pairs[pair] = True
        except TranslationError:
            pairs[pair] = False
    return {"backend": "marian", "pairs_cached": pairs,
            "first_use_download_bytes_per_pair": {pair: spec["archive_bytes"] for pair, spec in MODEL_SPECS.items()}}


def _download_archive(spec: dict[str, Any], destination: Path) -> None:
    request = urllib.request.Request(spec["url"], headers={"User-Agent": "LinkScribe/model-setup"})
    start = time.monotonic()
    size = 0
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(request, timeout=60) as response, destination.open("wb") as output:
            while chunk := response.read(4 * 1024 * 1024):
                size += len(chunk)
                if size > spec["archive_bytes"] or time.monotonic() - start > 600:
                    raise TranslationError("Translation model download exceeded its size or time limit. Please retry model setup.")
                output.write(chunk)
                digest.update(chunk)
    except (OSError, TimeoutError, http.client.HTTPException) as exc:
        raise TranslationError("Unable to download the public translation model. Check the connection and retry; the original transcript is retained.") from exc
    if size != spec["archive_bytes"] or digest.hexdigest() != spec["archive_sha256"]:
        raise TranslationError("The translation model download failed its checksum. No model was installed; retry model setup.")


def _extract_model(archive_path: Path, output: Path) -> None:
    with zipfile.ZipFile(archive_path) as archive:
        selected = []
        for info in archive.infolist():
            path = Path(info.filename)
            if (path.is_absolute() or len(path.parts) != 1 or "\\" in info.filename
                    or path.name in {".", ".."} or stat.S_ISLNK(info.external_attr >> 16)
                    or info.flag_bits & 1):
                raise TranslationError("The model archive contains an unsafe member.")
            if info.filename in EXTRACT_FILES:
                selected.append(info)
        if ({item.filename for item in selected} != EXTRACT_FILES or len(selected) != len(EXTRACT_FILES)
                or sum(item.file_size for item in selected) > 1_100_000_000):
            raise TranslationError("The model archive contents do not match the expected model.")
        for info in selected:
            with archive.open(info) as source, (output / info.filename).open("wb") as destination:
                shutil.copyfileobj(source, destination, 4 * 1024 * 1024)


def prepare_model(pair: str, *, repair: bool = False) -> Path:
    if pair not in MODEL_SPECS:
        raise TranslationError("Select en-el or el-en for model setup.")
    root = cache_root()
    directory = root / pair
    with _setup_lock:
        if directory.exists() and not repair:
            _read_manifest(directory, pair, verify_files=True)
            return directory
        try:
            from ctranslate2.converters import MarianConverter
            import sentencepiece  # noqa: F401: check all required runtime packages before downloading.
        except ImportError as exc:
            raise TranslationError("Install the core dependencies from requirements.txt, including sentencepiece, for local English/Greek translation.") from exc
        try:
            root.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(root).free < 2_200_000_000:
                raise TranslationError("Translation model setup needs about 2.2 GB of temporary free disk space. The final model uses about 250 MB per direction.")
            with tempfile.TemporaryDirectory(prefix=".prepare-", dir=root) as temporary:
                work = Path(temporary)
                archive = work / "source.zip"
                _download_archive(MODEL_SPECS[pair], archive)
                original = work / "original"
                original.mkdir()
                _extract_model(archive, original)
                converted = work / "converted"
                MarianConverter(str(original / WEIGHTS_NAME), [str(original / VOCAB_NAME)]).convert(
                    str(converted), quantization="int8")
                for name in ("source.spm", "target.spm", "LICENSE", "README.md"):
                    shutil.copyfile(original / name, converted / name)
                manifest = {"format": "linkscribe-marian-v1", "pair": pair,
                            "source": MODEL_SPECS[pair], "license": "CC-BY-4.0",
                            "quantization": "int8", "converter_version": importlib.metadata.version("ctranslate2"),
                            "files": {name: {"bytes": (converted / name).stat().st_size,
                                              "sha256": _sha256(converted / name)} for name in sorted(RUNTIME_FILES)}}
                (converted / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                _read_manifest(converted, pair, verify_files=True)
                # A repair retains the previous cache until its verified replacement
                # is ready. It never touches transcripts or another model's directory.
                if directory.exists():
                    # Keep the old cache outside the disposable preparation directory.
                    # If both installation and rollback fail, cleanup must not delete it.
                    backup = Path(tempfile.mkdtemp(prefix=f".repair-{pair}-", dir=root))
                    previous = backup / "previous"
                    try:
                        directory.rename(previous)
                    except OSError:
                        shutil.rmtree(backup, ignore_errors=True)
                        raise
                    try:
                        converted.rename(directory)
                    except OSError:
                        try:
                            previous.rename(directory)
                        except OSError as rollback_error:
                            raise TranslationError(
                                f"Translation model repair could not restore the previous cache. "
                                f"It is retained at {previous}; restore it to {directory} before retrying."
                            ) from rollback_error
                        shutil.rmtree(backup, ignore_errors=True)
                        raise
                    shutil.rmtree(backup, ignore_errors=True)
                else:
                    converted.rename(directory)
                _load_model.cache_clear()
        except TranslationError:
            raise
        except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
            raise TranslationError("The local translation model could not be prepared. Check free disk space and installed dependencies, then retry setup.") from exc
    return directory


def _threads() -> int:
    raw = os.getenv("LINKSCRIBE_TRANSLATION_THREADS", "4").strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise TranslationError("LINKSCRIBE_TRANSLATION_THREADS must be an integer from 1 through 32.") from exc
    if not 1 <= value <= 32:
        raise TranslationError("LINKSCRIBE_TRANSLATION_THREADS must be an integer from 1 through 32.")
    return value


@lru_cache(maxsize=1)
def _load_model(pair: str, root: str, threads: int):
    try:
        import ctranslate2
        import sentencepiece
        directory = Path(root) / pair
        if not directory.exists():
            directory = prepare_model(pair)
        _read_manifest(directory, pair, verify_files=True)
        engine = ctranslate2.Translator(str(directory), device="cpu", compute_type="int8",
                                       inter_threads=1, intra_threads=threads)
        source = sentencepiece.SentencePieceProcessor(model_file=str(directory / "source.spm"))
        target = sentencepiece.SentencePieceProcessor(model_file=str(directory / "target.spm"))
        return engine, source, target
    except TranslationError:
        raise
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        raise TranslationError("The local English/Greek translator could not start. Check its model setup and dependencies.") from exc


def release_model() -> None:
    """Drop the native translator cache at the end of an application phase."""
    if _load_model.cache_info().currsize:
        _load_model.cache_clear()
        gc.collect()


def model_details(source: str, target: str) -> dict[str, Any]:
    pair = _pair(source, target)
    _load_model(pair, str(cache_root()), _threads())
    manifest = _read_manifest(cache_root() / pair, pair, verify_files=False)
    return {"backend": "marian-ctranslate2", "pair": pair, "repository": MODEL_SPECS[pair]["repository"],
            "revision": MODEL_SPECS[pair]["revision"], "archive_sha256": MODEL_SPECS[pair]["archive_sha256"],
            "model_sha256": manifest["files"]["model.bin"]["sha256"], "license": "CC-BY-4.0",
            "ctranslate2": importlib.metadata.version("ctranslate2"),
            "sentencepiece": importlib.metadata.version("sentencepiece"),
            "settings": {"device": "cpu", "compute_type": "int8", "beam_size": 4, "length_penalty": 1.0,
                         "max_source_tokens": MAX_SOURCE_TOKENS, "max_decoding_length": MAX_TARGET_TOKENS,
                         "max_input_length": 0, "inter_threads": 1, "intra_threads": _threads()}}


def _fragments(text: str, tokenizer):
    """Bound actual tokens without dropping any source characters."""
    start = 0
    while start < len(text):
        remaining = text[start:]
        if len(tokenizer.encode(remaining, out_type=str)) <= MAX_SOURCE_TOKENS:
            yield remaining
            return
        low, high, length = 1, len(remaining), 0
        while low <= high:
            middle = (low + high) // 2
            if len(tokenizer.encode(remaining[:middle], out_type=str)) <= MAX_SOURCE_TOKENS:
                length = middle
                low = middle + 1
            else:
                high = middle - 1
        if not length:
            raise TranslationError("A source character cannot fit in the translation model input.")
        # Prefer a complete sentence where possible, otherwise a word boundary.
        sentences = [i + 1 for i, char in enumerate(remaining[:length])
                     if char.isspace() and i > 0 and remaining[i - 1] in ".!?;·"]
        words = [i + 1 for i, char in enumerate(remaining[:length]) if char.isspace()]
        boundaries = [i for i in sentences if i >= length // 2] or [i for i in words if i >= length // 2]
        if boundaries:
            length = max(boundaries)
        # Token counts need not be monotone at subword boundaries. Always check
        # the selected prefix itself, and decrease it until the limit is real.
        while length and len(tokenizer.encode(remaining[:length], out_type=str)) > MAX_SOURCE_TOKENS:
            length -= 1
        if not length:
            raise TranslationError("Unable to split this source within the translation model limit.")
        yield remaining[:length]
        start += length


def _sentence_units(text: str, source: str):
    """Use sentence-sized inputs for this sentence-trained translation model.

    Every character remains in a unit, including the whitespace between units.
    Common titles/initials and decimal points are not sentence boundaries.
    """
    punctuation = r"[.!?;\u037e]" if source == "el" else r"[.!?]"
    abbreviations = {"mr", "mrs", "ms", "dr", "prof", "sr", "jr", "st", "vs", "etc",
                     "e.g", "i.e", "κ", "κα", "δρ", "π.χ", "μ.μ", "π.μ"}
    start = 0
    for boundary in re.finditer(f"({punctuation})(\\s+)", text):
        if boundary.group(1) == ".":
            match = re.search(r"([\w.]+)$", text[:boundary.start()])
            preceding = match.group(1) if match else ""
            if (preceding.casefold() in abbreviations or
                    (len(preceding) == 1 and preceding.isupper()) or
                    (preceding.replace(".", "").isupper() and
                     re.fullmatch(r"(?:[^\W\d_]\.)+[^\W\d_]", preceding))):
                continue
        yield text[start:boundary.end()]
        start = boundary.end()
    if start < len(text):
        yield text[start:]


def _text_units(text: str, source: str):
    """Translate quoted content separately while preserving its delimiters.

    Marian can copy or distort an embedded foreign-language quotation. Splitting
    that content into an ordinary translation request keeps it as quoted text;
    it is never interpreted as an instruction. Apostrophes inside words remain
    ordinary text. Unmatched quotation marks are retained rather than dropped.
    """
    quotes = {'"': '"', "'": "'", "«": "»", "“": "”", "‘": "’"}
    start = index = 0
    while index < len(text):
        opening = text[index]
        closing = quotes.get(opening)
        if (closing is None or
                (opening in {"'", '"'} and index > 0 and text[index - 1].isalnum())):
            index += 1
            continue
        end = index + 1
        while end < len(text):
            if text[end] == closing:
                apostrophe = (closing in {"'", "’"} and end > 0 and end + 1 < len(text)
                              and text[end - 1].isalnum() and text[end + 1].isalnum())
                if not apostrophe:
                    break
            end += 1
        if end == len(text):
            index += 1
            continue
        for sentence in _sentence_units(text[start:index], source):
            yield True, sentence
        yield False, opening
        for sentence in _sentence_units(text[index + 1:end], source):
            yield True, sentence
        yield False, closing
        start = index = end + 1
    for sentence in _sentence_units(text[start:], source):
        yield True, sentence


def _translate_batch(engine, source_tokenizer, target_tokenizer, texts: list[str]) -> list[str]:
    """One observable real inference boundary, also used by evaluation tooling."""
    tokens = [source_tokenizer.encode(text, out_type=str) for text in texts]
    if not tokens or any(not item or len(item) > MAX_SOURCE_TOKENS for item in tokens):
        raise TranslationError("A translation input exceeded the tokenizer limit.")
    try:
        outputs = engine.translate_batch(tokens, beam_size=4, length_penalty=1.0,
                                         max_decoding_length=MAX_TARGET_TOKENS, max_input_length=0,
                                         return_end_token=True)
    except (RuntimeError, ValueError, MemoryError) as exc:
        raise TranslationError("The local translator could not finish. The original transcript is retained.") from exc
    if len(outputs) != len(texts):
        raise TranslationError("The local translator returned an incomplete batch.")
    translated = []
    for output in outputs:
        hypothesis = output.hypotheses[0] if output.hypotheses else []
        if not hypothesis or hypothesis[-1] != "</s>" or len(hypothesis) >= MAX_TARGET_TOKENS:
            raise TranslationError("The local translator reached its output limit or returned incomplete text; the original transcript is retained.")
        text = target_tokenizer.decode(hypothesis[:-1]).strip()
        if not text or len(text.encode("utf-8")) > MAX_OUTPUT_BYTES:
            raise TranslationError("The local translator returned empty or oversized text.")
        translated.append(text)
    return translated


# A copied leading-zero decimal with exactly three fractional digits is read
# as a grouped integer in the other locale by the application's numeric guard.
# Limit the repair to explicit, unchanged SI-unit measurements, not arbitrary
# numbers, identifiers, times, quotations or translated unit spellings.
_COPIED_MEASUREMENT = re.compile(
    r"(?<![\w.,:/+\-−])(?P<number>0[.,][0-9]{3})(?![0-9.,:/])"
    r"[ \u00a0\u202f]+(?P<unit>g|kg|mg|ml|mL|L|mm|cm|km)(?![\w/·^]|[.,]\w)"
)


def _localize_copied_measurements(original: str, translated: str, source: str, target: str) -> str:
    if (source, target) not in {("en", "el"), ("el", "en")}:
        return translated
    if any(mark in original or mark in translated for mark in '\"\'“”«»‘’'):
        return translated  # Literal quoted spellings may intentionally stay unchanged.
    source_separator = "." if source == "en" else ","
    target_separator = "," if target == "el" else "."
    measurements = {(m.group("number"), m.group("unit"))
                    for m in _COPIED_MEASUREMENT.finditer(original)
                    if source_separator in m.group("number")}

    if not measurements:
        return translated
    # Count even embedded and overlapping copies, in linear scans.
    source_counts = Counter(re.findall(r"(?=(0[.,][0-9]{3}))", original))
    target_counts = Counter(re.findall(r"(?=(0[.,][0-9]{3}))", translated))

    def localize(match: re.Match[str]) -> str:
        token, unit = match.group("number", "unit")
        if ((token, unit) not in measurements or source_counts[token] != 1
                or target_counts[token] != 1):
            return match.group()
        return token.replace(source_separator, target_separator) + match.group()[len(token):]

    return _COPIED_MEASUREMENT.sub(localize, translated)


# Repair only the observed imperative audio-channel mistranslation, where
# both fragments independently identify the same single channel and action
# position. Never infer a missing object or rewrite an unrelated Greek verb.
_AUDIO_MUTE_OBJECTS = {
    "audience": r"του\s+κοινού",
    "audio": r"ήχου",
    "microphone": r"του\s+μικροφώνου",
}
_AUDIO_MUTE_SOURCE = re.compile(
    r"^mute\s+the\s+(audience|audio|microphone)\s+channel(?=\s+and\b|[.!?]?$)", re.I
)


def _repair_audio_mute(original: str, translated: str, source: str, target: str) -> str:
    if (source, target) != ("en", "el"):
        return translated
    match = _AUDIO_MUTE_SOURCE.match(original)
    if (not match or len(re.findall(r"\bchannel\b", original, re.I)) != 1
            or len(re.findall(r"\bmute\b", original, re.I)) != 1
            or re.search(r"\b(?:unmute|shak\w*|mov\w*)\b", original, re.I)
            or any(c in original or c in translated for c in '\n\r"\'«»“”‘’')):
        return translated
    object_pattern = _AUDIO_MUTE_OBJECTS[match.group(1).lower()]
    wrong = re.match(r"^(Κούνησε|κούνησε)\s+το\s+κανάλι\s+" + object_pattern
                     + r"(?=\s+και\b|[.!?]?$)", translated)
    if (not wrong or len(re.findall(r"\bκανάλι\b", translated)) != 1
            or len(re.findall(r"\bκούνησε\b", translated, re.I)) != 1
            or bool(re.match(r"\s+and\b", original[match.end():], re.I))
            != bool(re.match(r"\s+και\b", translated[wrong.end():]))):
        return translated
    # Keep every other character, including the channel and following clause.
    replacement = "Σίγασε" if wrong.group(1)[0].isupper() else "σίγασε"
    return replacement + translated[wrong.end(1):]


# Marian can translate the personal name Άρης as the planet Mars. Only
# repair the observed human-subject readings with matching explicit verbs.
_ARIS_SUBJECT = re.compile(r"\b[Οο]\s+Άρης\s+(μέτρησε|ζήτησε)\b")
_ARIS_TARGET_VERBS = {"μέτρησε": "measured", "ζήτησε": "(?:requested|asked)"}


def _repair_aris_subject(original: str, translated: str, source: str, target: str) -> str:
    if (source, target) != ("el", "en"):
        return translated
    if any(c in original or c in translated for c in '\n\r"«»“”‘’'):
        return translated
    match = _ARIS_SUBJECT.search(original)
    if (not match or len(re.findall(r"\b[ΆάΑα]ρη(?:ς|σ)?\b", original)) != 1
            or len(re.findall(r"\bMars\b", translated, re.I)) != 1
            or re.search(r"\b(?:Aris|Ares)\b", translated, re.I)
            or re.search(r"\b(?:πλανήτ\w*|θεό[ςσ]?|θεού|θεών|μυθολογ\w*|διαστημ\w*|τροχι\w*|αστρονομ\w*)\b", original, re.I)
            or re.search(r"\b(?:planet\w*|god\w*|myth\w*|spacecraft|orbit\w*|astronom\w*)\b", translated, re.I)):
        return translated
    wrong = re.search(r"(?<![\w-])Mars(?=\s+" + _ARIS_TARGET_VERBS[match.group(1)] + r"\b)", translated)
    if wrong is None:
        return translated
    return translated[:wrong.start()] + "Aris" + translated[wrong.end():]


# The sentence-trained backend can read a detached quotation introduction as
# legal sentencing. Repair only a text-bearing subject, an exact inclusion
# verb, and a matched Greek introduction immediately before a real quote.
_QUOTED_SENTENCE_SUBJECTS = {
    "interview": r"συνέντευξη",
    "transcript": r"(?:μεταγραφή|απομαγνητοφώνηση)",
    "recording": r"(?:ηχογράφηση|καταγραφή)",
    "document": r"έγγραφο",
    "paragraph": r"παράγραφος",
    "article": r"άρθρο",
}
_QUOTED_SENTENCE_SOURCE = re.compile(
    r"(?:an?|one|the|this|that)\s+(interview|transcript|recording|document|paragraph|article)"
    r"\s+(?:included|contained|includes|contains)\s+the\s+sentence\s*([:,])", re.I
)


def _repair_quoted_sentence(original: str, translated: str, source: str, target: str,
                            followed_by_quote: bool) -> str:
    if (source, target) != ("en", "el") or not followed_by_quote:
        return translated
    match = _QUOTED_SENTENCE_SOURCE.fullmatch(original)
    if not match:
        return translated
    subject = _QUOTED_SENTENCE_SUBJECTS[match.group(1).lower()]
    wrong = re.fullmatch(
        r"(?:μια|μία|ένα|η|το|αυτή η|αυτό το|εκείνη η|εκείνο το)\s+" + subject
        + r"\s+(?:περιελάμβανε|περιλάμβανε|περιλαμβάνει|περιείχε|περιέχει)\s+"
        + r"(?P<object>την?\s+ποινή)\s*" + re.escape(match.group(2)),
        translated, re.I,
    )
    if not wrong:
        return translated
    start, end = wrong.span("object")
    return translated[:start] + "την πρόταση" + translated[end:]


def _quote_context_units(text: str, source: str):
    """Retain original units and mark only real, upcoming opening delimiters."""
    units = iter(_text_units(text, source))
    current, following = next(units, None), next(units, None)
    inside = False
    while current is not None:
        after = next(units, None)
        translate, value = current
        # A quoted short punishment or a legal statement is ambiguous. Require
        # a complete, multiword English sentence and exclude obvious legal cues.
        quoted_text = after[1] if after is not None and after[0] else ""
        before_opening = bool(translate and not inside and following is not None
                              and not following[0] and source == "en"
                              and len(re.findall(r"\b[A-Za-z]+\b", quoted_text)) >= 3
                              and re.search(r"[.!?]\s*$", quoted_text)
                              and not re.search(r"\b(?:court|judge|judicial|prison|jail|custody|"
                                                r"sentenc\w*|convict\w*|punish\w*|penalt\w*|"
                                                r"imprison\w*|parole|probation)\b", quoted_text, re.I))
        yield translate, value, before_opening
        if not translate:
            inside = not inside
        current, following = following, after


# Experimental only: compare bounded context windows against the sentence
# baseline on exposed development regressions. Default behaviour is unchanged.
def _context_window(source: str, target: str) -> int:
    if (source, target) != ("en", "el"):
        return 1
    raw = os.getenv("LINKSCRIBE_MARIAN_CONTEXT_TRIAL", "1")
    if raw not in {"1", "2", "3"}:
        raise TranslationError("Marian context trial must use 1, 2 or 3 sentences.")
    return int(raw)


def _context_trial_units(text: str, source: str, tokenizer, window: int):
    """Coalesce at most three complete unquoted sentences within one paragraph.

    Never span a segment, quote, explicit non-single-space boundary, or the
    exact native tokenizer limit. Preserve every source character in order.
    """
    units = _quote_context_units(text, source)
    if window == 1 or source != "en":
        yield from units
        return
    if window not in {2, 3}:
        raise ValueError("Invalid context window")
    pending = ""
    count = 0
    inside_quote = False
    for translate, unit, before_quote in units:
        # Do not combine a quote introduction, quoted content, a standalone
        # imperative repair, or a sentence with an ambiguous internal delimiter.
        core = unit.strip()
        eligible = (translate and not inside_quote and not before_quote
                    and bool(core) and core.endswith(".")
                    and not any(mark in core for mark in '\n\r"\'«»“”‘’')
                    and not _AUDIO_MUTE_SOURCE.match(core))
        if eligible and pending and count < window:
            combined = pending + unit
            if (pending.endswith(". ") and not unit[0].isspace()
                    and len(tokenizer.encode(combined.strip(), out_type=str)) <= MAX_SOURCE_TOKENS):
                pending = combined
                count += 1
                continue
        if pending:
            yield True, pending, False
            pending, count = "", 0
        if eligible:
            pending, count = unit, 1
        else:
            yield translate, unit, before_quote
        if not translate:
            inside_quote = not inside_quote
    if pending:
        yield True, pending, False


# Context grouping can yield a well-formed native response which silently
# loses an entire sentence (or fuses two). Do not use that grouped response.
# This is a conservative experimental trigger, not semantic verification:
# a valid merged paraphrase may also trigger a sentencewise fallback.
def _recover_context_omissions(engine, source_tokenizer, target_tokenizer,
                               originals: list[str], translated: list[str]) -> list[str]:
    projected = list(translated)
    pending: list[tuple[int, str, str, str]] = []
    replacements: dict[int, list[str]] = {}
    for index, (original, text) in enumerate(zip(originals, translated)):
        units = list(_sentence_units(original, "en"))
        if not (2 <= len(units) <= 3 and all(u.rstrip().endswith(".") for u in units)):
            continue
        complete = sum(u.rstrip().endswith(".") for u in _sentence_units(text, "en"))
        if complete >= len(units):
            continue
        replacements[index] = []
        for unit in units:
            # Grouped source was admitted under the native token cap. Individual
            # units are independently checked again by _translate_batch, which
            # fails closed rather than truncating in a non-monotone tokenizer.
            before = unit[:len(unit) - len(unit.lstrip())]
            after = unit[len(unit.rstrip()):]
            pending.append((index, before, unit.strip(), after))
    # One fallback per constituent sentence, no recursive retries. Preserve
    # the existing native batch cap even when several grouped replies fail.
    for start in range(0, len(pending), MAX_BATCH_ITEMS):
        batch = pending[start:start + MAX_BATCH_ITEMS]
        results = _translate_batch(engine, source_tokenizer, target_tokenizer,
                                   [original for _, _, original, _ in batch])
        for (index, before, _, after), text in zip(batch, results):
            replacements[index].append(before + text + after)
    for index, pieces in replacements.items():
        projected[index] = "".join(pieces)
    return projected


def translate_segments(segments: list[dict[str, Any]], source: str, target: str) -> list[dict[str, Any]]:
    if not isinstance(segments, list):
        raise TranslationError("A transcript must contain a list of text segments.")
    for segment in segments:
        if not isinstance(segment, dict) or not isinstance(segment.get("text"), str):
            raise TranslationError("Every transcript segment must contain text.")
        try:
            segment["text"].encode("utf-8")
        except UnicodeError as exc:
            raise TranslationError("Transcript text contains invalid Unicode.") from exc
    if source == target or not any(segment["text"].strip() for segment in segments):
        return [dict(segment) for segment in segments]
    pair = _pair(source, target)
    window = _context_window(source, target)
    engine, source_sp, target_sp = _load_model(pair, str(cache_root()), _threads())
    parts: list[list[str | None]] = [[] for _ in segments]
    batch: list[tuple[int, int, str, str, str, bool]] = []

    def finish():
        if not batch:
            return
        originals = [text for _, _, _, text, _, _ in batch]
        translated = _translate_batch(engine, source_sp, target_sp, originals)
        if window > 1:
            translated = _recover_context_omissions(engine, source_sp, target_sp, originals, translated)
        for (index, position, before, original, after, before_quote), text in zip(batch, translated):
            text = _repair_audio_mute(original, text, source, target)
            text = _repair_aris_subject(original, text, source, target)
            text = _repair_quoted_sentence(original, text, source, target, before_quote)
            parts[index][position] = before + text + after
        batch.clear()

    for index, segment in enumerate(segments):
        for translate, unit, before_quote in _context_trial_units(segment["text"], source, source_sp, window):
            if not translate or not unit.strip():
                parts[index].append(unit)
                continue
            for fragment in _fragments(unit, source_sp):
                if not fragment.strip():
                    parts[index].append(fragment)
                    continue
                before = fragment[:len(fragment) - len(fragment.lstrip())]
                after = fragment[len(fragment.rstrip()):]
                position = len(parts[index])
                parts[index].append(None)
                batch.append((index, position, before, fragment.strip(), after, before_quote and fragment == unit))
                if len(batch) == MAX_BATCH_ITEMS:
                    finish()
    finish()
    return [{**segment, "text": _localize_copied_measurements(
                segment["text"], "".join(translated), source, target) if translated else segment["text"]}
            for segment, translated in zip(segments, parts)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prepare local English/Greek translation models (no token or paid API).")
    parser.add_argument("--pair", choices=["en-el", "el-en", "both"], default="both")
    parser.add_argument("--repair", action="store_true", help="Rebuild selected caches from verified upstream archives.")
    arguments = parser.parse_args()
    try:
        for selected in MODEL_SPECS if arguments.pair == "both" else [arguments.pair]:
            print(f"Preparing {selected}: initial download about 879 MB; final model about 250 MB.", flush=True)
            print(prepare_model(selected, repair=arguments.repair), flush=True)
    except TranslationError as error:
        parser.exit(1, str(error) + "\n")
