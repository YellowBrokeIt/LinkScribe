"""Replay retained native output from artifact 17245141853, not fresh ASR."""
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch
import zipfile

import numpy as np

import app
import asr_coverage_review as review


EXPECTED = '10c512db7de79593ba4f56a63b9830604c187fe0f6519e3916e643ff338c6e00'
EXPECTED_WARNING = (
    'Review audio at 00:07:32–00:07:57, 00:09:58–00:10:23, 00:10:52–00:11:19: '
    'sound may be missing from the transcript or may be non-speech. Original recognized text retained.'
)


def main(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == EXPECTED
    with zipfile.ZipFile(path) as archive:
        report = json.loads(archive.read('comparison.json'))
    results = []
    for case, detail in report['cases'].items():
        for arm, observed in detail['arms'].items():
            if observed['status'] != 'accepted':
                continue
            # The actual PCM is not in this artifact. Use a constant nonzero
            # array of the measured length to isolate the new native-score
            # diagnostic from the old waveform-based advisory.
            audio = np.full(detail['pcm']['sample_count'], 0.001, np.float32)
            raw = observed['raw_segments']
            scores = [row['no_speech_prob'] for row in raw if row['text'].strip()]
            expected = EXPECTED_WARNING if case == 'film' and arm == 'zero_temperature' else None
            assert review.review_warning(audio, observed['segments'], no_speech_scores=scores) == expected
            scope = 'helper only (whole-recording VAD corroboration would be needed)'
            if not all(score > app.ASR_NO_SPEECH_THRESHOLD for score in scores):
                native = [SimpleNamespace(**row) for row in raw]
                engine = SimpleNamespace(transcribe=lambda *args, **kwargs:
                    (iter(native), SimpleNamespace(**observed['info'])))
                with patch.object(app, '_decode_bounded_audio', return_value=audio), \
                        patch.object(app, '_whisper_model', return_value=engine):
                    result = app._recognize(Path('owned.wav'), 'auto', 'small')
                assert result.segments == observed['segments']
                assert result.warnings == ([expected] if expected else [])
                scope = 'production recognition with controlled native boundaries'
            results.append(dict(case=case, arm=arm, scope=scope, warning=expected))
    assert len(results) == 10
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
