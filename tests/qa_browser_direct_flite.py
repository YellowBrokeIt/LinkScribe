"""Isolated browser QA adapter: synthesize the same owned SLT speech via libflite.

Only fixture generation changes. The maintained real-ASR/browser runner and
its assertions are untouched; there is no stub or silent fallback.
"""
from pathlib import Path
import ctypes
import hashlib
import os
import subprocess
import sys
import wave
import smoke_browser as browser


def synthesize(path):
    core = ctypes.CDLL('libflite.so.1')
    slt = ctypes.CDLL('libflite_cmu_us_slt.so.1')
    core.flite_init.argtypes = []
    core.flite_init.restype = ctypes.c_int
    if core.flite_init() != 0:
        raise RuntimeError('Flite initialization failed')
    slt.register_cmu_us_slt.argtypes = [ctypes.c_char_p]
    slt.register_cmu_us_slt.restype = ctypes.c_void_p
    slt.unregister_cmu_us_slt.argtypes = [ctypes.c_void_p]
    slt.unregister_cmu_us_slt.restype = None
    core.flite_text_to_speech.argtypes = [ctypes.c_char_p, ctypes.c_void_p, ctypes.c_char_p]
    core.flite_text_to_speech.restype = ctypes.c_float
    voice = slt.register_cmu_us_slt(None)
    if not voice:
        raise RuntimeError('SLT voice initialization failed')
    try:
        seconds = core.flite_text_to_speech(browser.SPEECH.encode('utf-8'), voice, os.fsencode(path))
        if not 0 < seconds < 30:
            raise RuntimeError('Invalid native speech duration')
    finally:
        slt.unregister_cmu_us_slt(voice)


def make_audio(path):
    path = Path(path).resolve()
    if path.exists():
        raise FileExistsError(path)
    subprocess.run([sys.executable, str(Path(__file__).resolve()), '--synthesize', str(path)],
                   check=True, timeout=30)
    with wave.open(str(path), 'rb') as handle:
        if (handle.getnchannels(), handle.getsampwidth(), handle.getframerate(), handle.getcomptype()) != (1, 2, 16000, 'NONE'):
            raise RuntimeError('Unexpected native Flite PCM format')
        duration = handle.getnframes() / handle.getframerate()
        if not 0 < duration < 30:
            raise RuntimeError('Invalid native Flite WAV duration')
        pcm = handle.readframes(handle.getnframes())
        if len(pcm) != handle.getnframes() * 2 or not any(pcm):
            raise RuntimeError('Incomplete or silent native Flite WAV')
    return {'source': 'owned_text_synthesized_with_native_libflite_slt', 'text': browser.SPEECH,
            'seconds': round(duration, 3), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'pcm_sha256': hashlib.sha256(pcm).hexdigest()}


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--synthesize':
        synthesize(Path(sys.argv[2]))
        return 0
    original = browser.make_audio
    browser.make_audio = make_audio
    try:
        return browser.main()
    finally:
        browser.make_audio = original


if __name__ == '__main__':
    raise SystemExit(main())
