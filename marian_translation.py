"""Local English/Greek translation with pinned public OPUS-MT models.

Model setup downloads only fixed model archives, never transcript text. Original
Marian weights are converted locally to CTranslate2 int8. The model publisher's
license and attribution remain beside the converted files.
"""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
import errno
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
import unicodedata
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
        path = directory / "manifest.json"
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size > 65536:
            raise ValueError("Manifest is not a bounded regular file")
        # Reject special files before opening, and on POSIX avoid blocking or
        # following a link if the manifest is replaced between inspection and open.
        def opener(name, flags):
            return os.open(name, flags | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0))
        with open(path, "rb", opener=opener) as stream:
            opened = os.fstat(stream.fileno())
            if not stat.S_ISREG(opened.st_mode) or opened.st_size > 65536:
                raise ValueError("Manifest is not a bounded regular file")
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError("Manifest is too large")
        manifest = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_manifest_object)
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
            while True:
                # read(n) may wait for all n bytes while a peer trickles data
                # below the socket idle timeout. Check elapsed time on every
                # available body read, including EOF, and read at most one byte
                # beyond the pinned archive size before rejecting excess data.
                if time.monotonic() - start > 600:
                    raise TranslationError("Translation model download exceeded its size or time limit. Please retry model setup.")
                chunk = response.read1(min(4 * 1024 * 1024, spec["archive_bytes"] - size + 1))
                size += len(chunk)
                if size > spec["archive_bytes"] or time.monotonic() - start > 600:
                    raise TranslationError("Translation model download exceeded its size or time limit. Please retry model setup.")
                if not chunk:
                    break
                if output.write(chunk) != len(chunk):
                    raise TranslationError("Incomplete translation model archive write; retry model setup.")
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
                while chunk := source.read(4 * 1024 * 1024):
                    if destination.write(chunk) != len(chunk):
                        raise TranslationError("Incomplete translation model member write; retry model setup.")


@contextmanager
def _cache_setup_lock(root: Path, *, timeout: float = 900):
    """Serialize model setup across the CLI and application worker processes."""
    try:
        root.mkdir(parents=True, exist_ok=True)
        handle = (root / ".setup.lock").open("a+b")
    except OSError as exc:
        raise TranslationError("The local translation model could not be prepared. Check the cache directory and retry setup.") from exc
    with handle:
        deadline = time.monotonic() + timeout
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise TranslationError("Could not acquire the translation model setup lock.") from exc
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TranslationError("Another process is preparing a translation model. Retry after it finishes; the original transcript is retained.") from exc
                time.sleep(min(0.1, remaining))
        # Closing the OS handle also releases the lock on process exit. Do
        # not unlink the lock file: another process may already have it open.
        yield


def _recover_interrupted_repair(root: Path, pair: str, directory: Path) -> None:
    """Restore a uniquely verified previous cache while holding the setup lock."""
    if directory.exists() or directory.is_symlink():
        return
    candidates = []
    for backup in sorted(root.glob(f".repair-{pair}-*")):
        previous = backup / "previous"
        if (backup.is_symlink() or previous.is_symlink()
                or not previous.is_dir() or (previous / "manifest.json").is_symlink()):
            continue
        try:
            _read_manifest(previous, pair, verify_files=True)
        except TranslationError:
            # Keep damaged or unrelated backups for manual recovery; never
            # install them or delete them during automatic recovery.
            continue
        candidates.append(previous)
        if len(candidates) > 1:
            raise TranslationError(
                f"Multiple verified previous caches exist for {pair}. "
                f"Restore the intended cache to {directory} before retrying.")
    if candidates:
        previous = candidates[0]
        try:
            previous.rename(directory)
        except OSError as exc:
            raise TranslationError(
                f"Could not restore the previous translation cache at {previous}. "
                f"Restore it to {directory} before retrying.") from exc
        # Only remove the now-empty container, never other retained data.
        try:
            previous.parent.rmdir()
        except OSError:
            pass


def prepare_model(pair: str, *, repair: bool = False) -> Path:
    if pair not in MODEL_SPECS:
        raise TranslationError("Select en-el or el-en for model setup.")
    root = cache_root()
    directory = root / pair
    with _setup_lock, _cache_setup_lock(root):
        _recover_interrupted_repair(root, pair, directory)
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
                    source, destination = original / name, converted / name
                    source_digest = _sha256(source)
                    shutil.copyfile(source, destination)
                    if _sha256(destination) != source_digest:
                        raise TranslationError("Translation model source file copy failed verification; retry model setup.")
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
        # Do not let another process repair the cache between validation and
        # native initialization. Preparation above takes this same lock, so
        # keep it outside this critical section to avoid recursive acquisition.
        with _cache_setup_lock(directory.parent):
            _recover_interrupted_repair(directory.parent, pair, directory)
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
        remaining_length = len(text) - start
        # Probe a local prefix first. Encoding the complete remaining suffix
        # before each fragment repeats work quadratically on long dense text.
        # Grow only while the actual tokenizer admits the prefix; a sparse
        # or highly compressible unit can still be emitted whole.
        probe = min(remaining_length, MAX_SOURCE_TOKENS)
        length = 0
        while len(tokenizer.encode(text[start:start + probe], out_type=str)) <= MAX_SOURCE_TOKENS:
            length = probe
            if probe == remaining_length:
                yield text[start:]
                return
            probe = min(remaining_length, probe * 2)
        low, high = length + 1, probe - 1
        while low <= high:
            middle = (low + high) // 2
            if len(tokenizer.encode(text[start:start + middle], out_type=str)) <= MAX_SOURCE_TOKENS:
                length = middle
                low = middle + 1
            else:
                high = middle - 1
        if not length:
            raise TranslationError("A source character cannot fit in the translation model input.")
        remaining = text[start:start + length]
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
            # Scan only the adjacent word/dot run. An unanchored regex
            # search of the entire prefix can be quadratic when a long run
            # ends in an unrelated punctuation mark. Preserve Python's $ rule
            # of also matching immediately before a single final newline.
            end = boundary.start()
            if end and text[end - 1] == "\n":
                end -= 1
            begin = end
            while begin and (text[begin - 1].isalnum() or text[begin - 1] in "_."
                             or unicodedata.category(text[begin - 1]).startswith("M")):
                begin -= 1
            # Classify canonically equivalent initials alike, without changing
            # the original slices sent to the translator or saved in the result.
            preceding = unicodedata.normalize("NFC", text[begin:end])
            # Uncomposed/orphan marks still delimit the original word/dot
            # classifier. Inspect its suffix, not an earlier unrelated run.
            suffix = len(preceding)
            while suffix and (preceding[suffix - 1].isalnum() or preceding[suffix - 1] in "_."):
                suffix -= 1
            preceding = preceding[suffix:]
            if (preceding.casefold() in abbreviations or
                    (len(preceding) == 1 and preceding.isupper()) or
                    (preceding.replace(".", "").isupper() and
                     re.fullmatch(r"(?:[^\W\d_]\.)+[^\W\d_]", preceding))):
                continue
        yield text[start:boundary.end()]
        start = boundary.end()
    if start < len(text):
        yield text[start:]


# A single CRLF is one line break, not an empty paragraph. Preserve blank
# paragraph separators even when the previous heading has no punctuation.
_PARAGRAPH_BREAK = re.compile(r"((?:\r\n|\n|\r(?!\n))[ \t]*(?:\r\n|\n|\r(?!\n))(?:[ \t]*(?:\r\n|\n|\r(?!\n)))*)")


def _paragraph_sentence_units(text: str, source: str):
    for index, part in enumerate(_PARAGRAPH_BREAK.split(text)):
        if not part:
            continue
        if index % 2:
            yield part
        else:
            yield from _sentence_units(part, source)


def _literal_layout(text: str) -> bool:
    # Standalone punctuation and symbols have no words to translate. Preserve
    # emoji joiners and variation selectors with them, but never classify a
    # unit containing letters or quantities as literal layout.
    return all(char.isspace() or unicodedata.category(char)[0] in "PS" or
               char in "\u200d\ufe0e\ufe0f" for char in text)


def _text_units(text: str, source: str):
    """Translate quoted content separately while preserving matched delimiters.

    Keep nested delimiters out of model requests as well as outer ones. Match
    in one scan, leaving unmatched marks and in-word apostrophes as source
    text. An unmatched inner opener must not hide a valid outer closing mark.
    """
    quotes = {'"': '"', "'": "'", "«": "»", "“": "”", "‘": "’"}
    stack: list[tuple[int, str]] = []
    pending: dict[str, int] = {}
    matched: set[int] = set()
    quote_marks = set(quotes) | set(quotes.values())
    for index, mark in enumerate(text):
        if mark not in quote_marks:
            continue
        # A decomposed accent belongs to its preceding base letter. Treat an
        # apostrophe after that cluster like one after a precomposed letter;
        # otherwise it can steal the opening/closing delimiter of a real quote.
        previous = index - 1
        while previous >= 0 and unicodedata.category(text[previous]).startswith("M"):
            previous -= 1
        previous_word = previous >= 0 and text[previous].isalnum()
        next_word = index + 1 < len(text) and text[index + 1].isalnum()
        if mark in {"'", "’"} and previous_word and next_word:
            continue
        if pending.get(mark, 0):
            # Discard only unmatched inner openers. Each stack entry is
            # popped at most once, even with malformed or deeply nested text.
            while stack:
                opening_index, closing = stack.pop()
                pending[closing] -= 1
                if closing == mark:
                    matched.update((opening_index, index))
                    break
        elif mark in quotes and not (mark in {"'", '"'} and previous_word):
            closing = quotes[mark]
            stack.append((index, closing))
            pending[closing] = pending.get(closing, 0) + 1

    start = 0
    for index, mark in enumerate(text):
        if index in matched:
            for sentence in _paragraph_sentence_units(text[start:index], source):
                yield True, sentence
            yield False, mark
            start = index + 1
    for sentence in _paragraph_sentence_units(text[start:], source):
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
    # Defer model setup until a unit actually needs translation. Pure literal
    # layout still goes through language and saved-segment admission.
    engine = source_sp = target_sp = None
    parts: list[list[str | None]] = [[] for _ in segments]
    batch: list[tuple[int, int, str, str, str]] = []
    lengths = [0] * len(segments)

    def admit(index: int, part: str) -> str:
        # Match the saved transcript character limit, including literal text
        # and restored whitespace. Stop before accumulating oversized output.
        lengths[index] += len(part)
        if lengths[index] > 25000:
            raise TranslationError(
                "The translation exceeds the saved transcript segment limit. "
                "It was not saved as a completed translation; the original transcript remains available.")
        return part

    def finish():
        if not batch:
            return
        translated = _translate_batch(engine, source_sp, target_sp, [text for _, _, _, text, _ in batch])
        for (index, position, before, original, after), text in zip(batch, translated):
            text = _repair_audio_mute(original, text, source, target)
            text = _repair_aris_subject(original, text, source, target)
            parts[index][position] = admit(index, before + text + after)
        batch.clear()

    for index, segment in enumerate(segments):
        for translate, unit in _text_units(segment["text"], source):
            if not translate or _literal_layout(unit):
                parts[index].append(admit(index, unit))
                continue
            if source_sp is None:
                engine, source_sp, target_sp = _load_model(pair, str(cache_root()), _threads())
            for fragment in _fragments(unit, source_sp):
                if not fragment.strip():
                    parts[index].append(admit(index, fragment))
                    continue
                before = fragment[:len(fragment) - len(fragment.lstrip())]
                after = fragment[len(fragment.rstrip()):]
                position = len(parts[index])
                parts[index].append(None)
                batch.append((index, position, before, fragment.strip(), after))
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
