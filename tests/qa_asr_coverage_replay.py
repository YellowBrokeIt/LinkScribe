"""Replay the retained native transcripts on independently reconstructed PCM.

Usage: python tests/qa_asr_coverage_replay.py <artifact.zip> <new-work-directory>
No model inference or network access. The old native quality result remains failed.
"""
import hashlib
import json
from pathlib import Path
import sys
import wave
import zipfile

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asr_coverage_review import review_regions, review_warning
from qa_bounded_mel_speech import prepare, digest

ARTIFACT_SHA = '2572760ba584e9023ebab7b8107a2f4f9e42fb4dc6752df52785f9be47dde712'
EXPECTED = {
    'en': [[(254720,632320,'stretched_repeat'),(693760,755200,'uncovered_sound')], []],
    'el': [[(704640,808000,'uncovered_sound'),(843200,936000,'uncovered_sound')],
           [(704640,808000,'uncovered_sound')]],
    'en_noise': [[], []],
}


def replay(artifact,work):
    with artifact.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==ARTIFACT_SHA
    with zipfile.ZipFile(artifact) as z:
        old,baseline,candidate,comparison = [json.loads(z.read(n+'.json')) for n in
            ('inputs','baseline','candidate','comparison')]
    assert comparison['screen_pass'] is False
    assert baseline['seed']==candidate['seed']==173
    spec=prepare(work)
    audio={}
    for lang in ('en','el'):
        assert all(spec[lang][k]==old[lang][k] for k in ('sha256','samples','decoded_sha256','clips','reference'))
        with wave.open(str(work/(lang+'.wav'))) as f:
            assert (f.getnchannels(),f.getsampwidth(),f.getframerate())==(1,2,16000)
            pcm=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2')
        audio[lang]=pcm.astype(np.float32)/32768
        if lang=='en':
            noise=np.random.default_rng(173).choice(np.array([-8,8],np.int32),len(pcm))
            audio['en_noise']=np.clip(pcm.astype(np.int32)+noise,-32768,32767).astype('<i2').astype(np.float32)/32768
    report={}
    for lang in EXPECTED:
        raw=audio[lang]; spec=old[lang]
        assert len(raw)==spec['samples'] and digest(raw)==spec['decoded_sha256']
        report[lang]={}
        for variant,worker,expected in zip(('baseline','candidate'),(baseline,candidate),EXPECTED[lang]):
            case=worker['cases'][lang]
            assert case['decoded']==[dict(samples=spec['samples'],sha256=spec['decoded_sha256'])]
            assert case['source_sha256']==spec['sha256']
            regions=review_regions(raw,case['segments'])
            assert regions==expected,(lang,variant,regions)
            report[lang][variant]=dict(regions=regions,warning=review_warning(raw,case['segments']),
                word_errors=case['edits']['word_errors'],deletions=case['edits']['deletions'])
        assert digest(raw)==spec['decoded_sha256']
    return report


if __name__=='__main__':
    print(json.dumps(replay(Path(sys.argv[1]),Path(sys.argv[2])),ensure_ascii=False,indent=2))
