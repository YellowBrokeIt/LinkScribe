"""Native development screen: baseline once, bounded review-only alternatives.

Uses the same retained licensed bilingual fixture and pinned Small model. No
production output is replaced. Synthetic non-speech controls are separate.
"""
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
import time
import wave

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from asr_targeted_recovery import RATE, MAX_TOTAL, plan, proposals, hypothetical

CAP = 7838314496
EDIT_KEYS = ('word_errors','substitutions','deletions','insertions')


def write_pcm(path, raw):
    scaled = raw * 32768
    assert raw.dtype == np.float32 and np.isfinite(raw).all()
    assert np.all(scaled == np.rint(scaled)) and np.all(scaled >= -32768) and np.all(scaled <= 32767)
    with path.open('xb') as stream, wave.open(stream,'wb') as f:
        f.setparams((1,2,RATE,0,'NONE','not compressed'))
        f.writeframes(scaled.astype('<i2').tobytes())


def read_pcm(path):
    with wave.open(str(path),'rb') as f:
        assert (f.getnchannels(),f.getsampwidth(),f.getframerate()) == (1,2,RATE)
        return np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float32)/32768


def scope():
    entry = next(line[3:] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
    base = Path('/sys/fs/cgroup') / entry.lstrip('/')
    limits = {name:(base/name).read_text().strip() for name in ('memory.max','memory.swap.max','cpu.max')}
    quota,period = map(int,limits['cpu.max'].split())
    assert limits['memory.max']==str(CAP) and limits['memory.swap.max']=='0' and quota==4*period
    return dict(group=entry,limits=limits)


def screen(cases, controls):
    failures=[]; improved=False
    assert set(cases)=={'en','el','en_noise'}
    for name,c in cases.items():
        if any(c['hypothetical_edits'][k]>c['baseline_edits'][k] for k in EDIT_KEYS):
            failures.append(name+': per-edit fidelity regression')
        improved |= c['hypothetical_edits']['deletions']<c['baseline_edits']['deletions']
        if any(p['error'] not in (None,'NoSpeech') for p in c['proposals']):
            failures.append(name+': invalid or failed crop')
        if name=='en_noise' and (c['proposals'] or c['hypothetical']!=c['baseline']):
            failures.append(name+': continuous-noise fallback changed')
    if not improved:
        failures.append('no deletion recovery')
    if len(controls)!=2 or any(p['error']!='NoSpeech' for p in controls):
        failures.append('non-speech control did not cleanly reject all proposed text')
    return dict(screen_pass=not failures,failures=failures,release_approval=False,semantic_quality='unreviewed')


def run(work, output):
    import resource
    import app
    import ctranslate2
    from qa_bounded_mel_speech import prepare, digest
    from smoke_real_asr_quality import sha256, checkpoint, word_edits
    assert os.environ.get('HF_HUB_OFFLINE')=='1' and os.environ.get('LINKSCRIBE_DEVICE')=='cpu'
    output.mkdir(parents=True,exist_ok=True)
    specs=prepare(work)
    raw=read_pcm(work/'en.wav')
    noise=np.random.default_rng(173).choice(np.array([-8,8],np.int32),len(raw))
    noisy=np.clip(np.rint(raw*32768).astype(np.int32)+noise,-32768,32767).astype(np.float32)/32768
    write_pcm(work/'en_noise.wav',noisy)
    specs['en_noise']=dict(samples=len(noisy),decoded_sha256=digest(noisy),sha256=sha256(work/'en_noise.wav'),reference=specs['en']['reference'])
    report=dict(scope_before=scope(),inputs=specs,cases={},controls=[],release_approval=False)
    decoder=app._decode_bounded_audio
    expected=None; observed=[]
    class NoSpeech(Exception): pass
    def verify_decode(*args,**kwargs):
        raw=decoder(*args,**kwargs)
        assert (len(raw),digest(raw))==expected
        observed.append(expected)
        return raw
    def recognize_file(path,raw,lang):
        nonlocal expected
        expected=(len(raw),digest(raw)); observed.clear(); ctranslate2.set_random_seed(173)
        try:
            r=app._recognize(path,lang,'small')
        except app.ReadableError as exc:
            if str(exc)=='No spoken words were detected in this recording.' and observed==[expected]:
                raise NoSpeech() from exc
            raise
        assert observed==[expected] and r.language==lang
        return r
    def crops(prefix):
        counter=0
        def recognize(raw,lang):
            nonlocal counter
            counter+=1
            path=work/f'{prefix}-crop-{counter}.wav'
            write_pcm(path,raw)
            assert digest(read_pcm(path))==digest(raw)
            return recognize_file(path,raw,lang).segments
        return recognize
    def serialize(ps):
        return [dict(window=asdict(p['window']),segments=p['segments'],error=p['error']) for p in ps]
    app._decode_bounded_audio=verify_decode
    try:
        for name,spec in specs.items():
            lang='el' if name=='el' else 'en'
            path=work/(name+'.wav'); raw=read_pcm(path)
            assert sha256(path)==spec['sha256'] and digest(raw)==spec['decoded_sha256'] and len(raw)==spec['samples']
            before=time.monotonic(); baseline=recognize_file(path,raw,lang); elapsed=time.monotonic()-before
            original=json.dumps(baseline.segments,ensure_ascii=False); before=time.monotonic()
            ps=proposals(raw,baseline.segments,lang,crops(name)); extra=time.monotonic()-before
            assert len(ps)<=3 and sum(p['window'].end-p['window'].start for p in ps)<=MAX_TOTAL
            merged=hypothetical(baseline.segments,ps)
            assert json.dumps(baseline.segments,ensure_ascii=False)==original and digest(raw)==spec['decoded_sha256']
            report['cases'][name]=dict(baseline=baseline.segments,baseline_warnings=baseline.warnings,
                proposals=serialize(ps),hypothetical=merged,baseline_seconds=elapsed,extra_seconds=extra,
                baseline_edits=word_edits(spec['reference'],' '.join(s['text'] for s in baseline.segments)),
                hypothetical_edits=word_edits(spec['reference'],' '.join(s['text'] for s in merged)))
            checkpoint(output/'targeted.json',report)
        # Constructed cue marks an already-covered first tone; the other two
        # isolated tone/noise regions are known non-speech, not acoustic music.
        t=np.arange(4*RATE)/RATE
        tone=np.rint(3000*(np.sin(2*np.pi*440*t)+np.sin(2*np.pi*659*t))/2).astype(np.float32)/32768
        n=np.random.default_rng(173).integers(-3000,3001,size=4*RATE).astype(np.float32)/32768
        audio=np.concatenate((tone,np.zeros(2*RATE,np.float32),tone,np.zeros(2*RATE,np.float32),n))
        pseudo=[dict(start=0,end=4,text='Constructed existing cue for negative control')]
        assert len(plan(audio,pseudo,'en'))==2
        report['controls']=serialize(proposals(audio,pseudo,'en',crops('non-speech')))
        report['scope_after']=scope(); assert report['scope_after']==report['scope_before']
        report['peak_rss_bytes']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        assert 0<report['peak_rss_bytes']<=CAP
        report.update(screen(report['cases'],report['controls']))
        checkpoint(output/'targeted.json',report)
        print(json.dumps({k:report[k] for k in ('screen_pass','failures','peak_rss_bytes')}))
        return int(not report['screen_pass'])
    finally:
        app._decode_bounded_audio=decoder


if __name__=='__main__':
    raise SystemExit(run(Path(sys.argv[1]),Path(sys.argv[2])))
