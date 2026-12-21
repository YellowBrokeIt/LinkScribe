"""Paired native development screen for conservative physical windows."""
import json
import logging
import math
import os
from pathlib import Path
import sys
import time
import wave

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from asr_safe_windows import RATE, MAX_SPAN, safe_windows
from asr_grouped_windows import coalesce_windows
from asr_window_recognition import transcribe_windows

CASES = ('en', 'el', 'en_noise')
EDITS = ('word_errors', 'substitutions', 'deletions', 'insertions')


def pcm(path):
    with wave.open(str(path), 'rb') as f:
        assert (f.getnchannels(), f.getsampwidth(), f.getframerate()) == (1, 2, RATE)
        return np.frombuffer(f.readframes(f.getnframes()), dtype='<i2').copy()


def noisy_pcm(samples, seed):
    noise = np.random.default_rng(seed).choice(np.array([-8, 8], np.int32), len(samples))
    return np.clip(samples.astype(np.int32) + noise, -32768, 32767).astype('<i2')


def group(spans):
    return coalesce_windows(spans, max_samples=MAX_SPAN)


def call_plan(audio, language, digest):
    spans = group(safe_windows(audio, language))
    return {'admitted': spans is not None, 'calls': [
        {'samples': b-a, 'sha256': digest(audio[a:b])}
        for a,b in (spans or [(0,len(audio))])]}


def prepare(work, evidence):
    import qa_asr_fanout_prefix as q
    from qa_asr_physical_prefix import partition
    from qa_bounded_mel_speech import prepare as bilingual, digest
    from smoke_real_asr_quality import sha256, checkpoint
    work.mkdir(parents=True, exist_ok=True); evidence.mkdir(parents=True, exist_ok=True)
    prefix = q.prepare(work, evidence)
    raw = pcm(work/'prefix.wav').astype(np.float32)/32768
    safe = safe_windows(raw, 'en')
    checkpoint(evidence/'geometry.json', dict(historical_match=prefix['historical_input_match'],
        decoded_sha256=digest(raw), safe=safe, previous=partition(raw)))
    assert prefix['historical_input_match'] and digest(raw)==prefix['decoded_sha256']
    assert safe==partition(raw) and len(safe)==14
    specs = bilingual(work)
    noisy = noisy_pcm(pcm(work/'en.wav'), q.SEED)
    path = work/'en_noise.wav'
    with path.open('xb') as stream, wave.open(stream, 'wb') as f:
        f.setparams((1,2,RATE,0,'NONE','not compressed')); f.writeframes(noisy.tobytes())
    specs['en_noise'] = dict(sha256=sha256(path), samples=len(noisy),
        decoded_sha256=digest(noisy.astype(np.float32)/32768), reference=specs['en']['reference'])
    for name in CASES:
        spec = specs[name]; raw = pcm(work/(name+'.wav')).astype(np.float32)/32768
        assert digest(raw)==spec['decoded_sha256'] and len(raw)==spec['samples']
        spec['language'] = 'el' if name=='el' else 'en'
        spec['plan'] = call_plan(raw, spec['language'], digest)
        assert spec['plan']['admitted'] == (name!='en_noise'), name
    checkpoint(evidence/'inputs.json', specs)


def run(work, evidence, variant):
    import qa_asr_fanout_prefix as q
    from qa_asr_retry_pressure import worker_imports, profile
    resource, ct, app, digest, sha256, checkpoint, word_edits = worker_imports()
    assert os.environ.get('HF_HUB_OFFLINE')=='1' and os.environ.get('LINKSCRIBE_DEVICE')=='cpu'
    specs = json.loads((evidence/'inputs.json').read_text(encoding='utf-8'))
    before = q.scope()
    engine = app._whisper_model('small')
    original, decode = engine.transcribe, app._decode_bounded_audio
    report = dict(variant=variant, seed=q.SEED, scope_before=before, cases={})
    calls, production, decoded, messages = [], [], [], []
    class Capture(logging.Handler):
        def emit(self, record): messages.append(record.getMessage())
    logger = logging.getLogger('faster_whisper'); handler=Capture(); oldlevel=logger.level
    logger.setLevel(logging.DEBUG); logger.addHandler(handler)
    def observed_native(audio, **kwargs):
        calls.append(dict(samples=len(audio),sha256=digest(audio),options=dict(kwargs)))
        return original(audio, **kwargs)
    def observed(audio, **kwargs):
        production.append(dict(kwargs))
        if variant=='baseline': return observed_native(audio, **kwargs)
        return transcribe_windows(observed_native, audio, kwargs, bound=app._bounded_asr_interval, window_transform=group)
    def observed_decode(*args, **kwargs):
        raw=decode(*args, **kwargs); decoded.append(dict(samples=len(raw),sha256=digest(raw))); return raw
    engine.transcribe, app._decode_bounded_audio = observed, observed_decode
    try:
        for name in CASES:
            spec=specs[name]; path=work/(name+'.wav'); assert sha256(path)==spec['sha256']
            calls.clear(); production.clear(); decoded.clear(); messages.clear(); ct.set_random_seed(q.SEED)
            start=time.monotonic(); case=dict(source_sha256=spec['sha256'])
            try:
                result=app._recognize(path,spec['language'],'small')
                case.update(segments=result.segments,language=result.language,warnings=result.warnings,
                    edits=word_edits(spec['reference'],' '.join(s['text'] for s in result.segments)))
            except app.ReadableError as exc:
                case['error']=str(exc)
            case.update(elapsed_seconds=time.monotonic()-start,decoded=decoded[:],production=production[:],
                        calls=calls[:],profile=profile(messages),native_messages=messages[:])
            report['cases'][name]=case
            report.update(scope_after=q.scope(),peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
            checkpoint(evidence/(variant+'.json'),report)
    finally:
        engine.transcribe,app._decode_bounded_audio=original,decode
        logger.removeHandler(handler); logger.setLevel(oldlevel)


def check_case(case, spec, expected, word_edits):
    if not (case.get('source_sha256')==spec['sha256'] and case.get('decoded')==[
            dict(samples=spec['samples'],sha256=spec['decoded_sha256'])] and
            len(case.get('production',[]))==1 and case.get('calls')==[
                dict(x,options=case['production'][0]) for x in expected]):
        raise ValueError('Uncontrolled recognition input or calls')
    if 'error' in case or not case.get('segments') or case.get('language')!=spec['language'] or case.get('warnings')!=[]:
        return False
    previous=-1
    for s in case['segments']:
        if not (math.isfinite(s['start']) and math.isfinite(s['end']) and
                0<=s['start']<s['end']<=spec['samples']/RATE and previous<=s['start'] and
                isinstance(s['text'],str) and s['text'].strip()):
            raise ValueError('Invalid saved timestamp or text')
        previous=s['start']
    if case['edits']!=word_edits(spec['reference'],' '.join(s['text'] for s in case['segments'])):
        raise ValueError('Saved metrics disagree with text')
    if not math.isfinite(case['elapsed_seconds']) or case['elapsed_seconds']<=0:
        raise ValueError('Invalid elapsed time')
    return True


def compare(a,b,specs,word_edits,scope_pass,rss_cap,seed):
    if (a['variant'],b['variant'])!=('baseline','candidate') or a['seed']!=b['seed'] or a['seed']!=seed:
        raise ValueError('Uncontrolled worker pair')
    if set(a['cases'])!=set(b['cases']) or set(a['cases'])!=set(specs) or set(specs)!=set(CASES):
        raise ValueError('Incomplete case set')
    failures=[]; details={}
    for r in (a,b):
        if not scope_pass(r['scope_before'],r['scope_after']) or not 0<r['peak_rss_bytes']<=rss_cap:
            failures.append(r['variant']+': resource scope')
    if a['scope_before']['group']==b['scope_before']['group']:
        failures.append('Workers not in separate scopes')
    for name in CASES:
        spec=specs[name]; x,y=a['cases'][name],b['cases'][name]
        full=[dict(samples=spec['samples'],sha256=spec['decoded_sha256'])]
        if x.get('production')!=y.get('production'):
            raise ValueError('Production options differ')
        plan=spec['plan']; expected=plan['calls']
        if (plan['admitted']!=(name!='en_noise') or sum(c['samples'] for c in expected)!=spec['samples'] or
                (len(expected)<2 if plan['admitted'] else expected!=full)):
            raise ValueError('Invalid admission plan')
        good_a=check_case(x,spec,full,word_edits); good_b=check_case(y,spec,expected,word_edits)
        if not (good_a and good_b): failures.append(name+': missing or rejected transcript'); continue
        same=all(x[k]==y[k] for k in ('segments','language','warnings','edits'))
        if name=='en_noise' and not same: failures.append(name+': fallback output changed')
        if any(y['edits'][k]>x['edits'][k] for k in EDITS): failures.append(name+': fidelity regression')
        details[name]=dict(admitted=plan['admitted'],same_output=same,
            baseline=x['edits'],candidate=y['edits'],elapsed_seconds=[x['elapsed_seconds'],y['elapsed_seconds']])
    return dict(screen_pass=not failures,failures=failures,cases=details,semantic_quality='unreviewed',release_approval=False)


if __name__=='__main__':
    if sys.argv[1:]==['preflight']:
        from qa_asr_retry_pressure import worker_imports
        worker_imports(); raise SystemExit(0)
    phase,work,evidence=sys.argv[1:]; work,evidence=Path(work),Path(evidence)
    if phase=='prepare': prepare(work,evidence)
    elif phase=='compare':
        import qa_asr_fanout_prefix as q
        from smoke_real_asr_quality import word_edits,checkpoint
        load=lambda name:json.loads((evidence/(name+'.json')).read_text(encoding='utf-8'))
        result=compare(load('baseline'),load('candidate'),load('inputs'),word_edits,q.scope_pass,q.RSS_CAP,q.SEED)
        checkpoint(evidence/'comparison.json',result); print(json.dumps(result)); raise SystemExit(int(not result['screen_pass']))
    elif phase in ('baseline','candidate'): run(work,evidence,phase)
    else: raise ValueError('Unknown phase')
