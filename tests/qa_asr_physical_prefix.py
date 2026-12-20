"""QA only: test physical silence windows on the exact retained long prefix."""
from dataclasses import replace
import json
import logging
import math
import os
from pathlib import Path
import sys
import time

import numpy as np
import qa_asr_fanout_prefix as q


def partition(audio):
    # Same digital-silence geometry as the prior physical screen. No oracle.
    if audio.ndim != 1 or not len(audio) or not np.isfinite(audio).all():
        raise ValueError('Expected finite mono PCM')
    frame = q.RATE // 50
    n = len(audio)
    frames = n // frame
    silent = ~np.any(audio[:frames * frame].reshape(frames, frame), axis=1)
    changes = (np.flatnonzero(np.diff(np.r_[False, silent, False])) * frame).tolist()
    candidates = [(a+b)//2 for a,b in zip(changes[::2], changes[1::2]) if b-a >= q.RATE*3//5]
    edges = [0]
    for target in [*candidates,n]:
        if target != n and (target-edges[-1] < 3*q.RATE or n-target < 3*q.RATE):
            continue
        while target-edges[-1] > 30*q.RATE:
            edges.append(edges[-1]+30*q.RATE)
        if target > edges[-1]:
            edges.append(target)
    return list(zip(edges,edges[1:]))


def physical(native, audio, options, events, bound, digest):
    spans = partition(audio)
    if options.get('language') != 'en':
        raise ValueError('Prefix fixture must use explicit English')
    first, info = native(audio[slice(*spans[0])], **options)
    def generate():
        for i,(a,b) in enumerate(spans):
            segments = first if i == 0 else native(audio[a:b], **options)[0]
            event = dict(start_sample=a,end_sample=b,sha256=digest(audio[a:b]),options=dict(options),segments=[])
            events.append(event)
            try:
                for segment in segments:
                    event['segments'].append(dict(start=float(segment.start),end=float(segment.end),text=segment.text))
                    start,end = bound(segment.start,segment.end,(b-a)/q.RATE)
                    yield replace(segment,start=start+a/q.RATE,end=end+a/q.RATE)
            finally:
                segments.close()
    return generate(),info


def compare(a,b,m):
    # Retain exact old source and fidelity/speed requirements.
    if not (m['sha256']==q.PREFIX_SHA and m['historical_input_match'] is True and
            m['samples']==2729273 and m['seconds']==m['samples']/q.RATE and m['repeats']==14 and
            m['reference']==q.words(' '.join([q.FIRST]+[q.FILLER]*14)) and m['marker']==['harbor','lighthouse']):
        raise ValueError('Historical input mismatch')
    if not (a['variant']=='baseline' and b['variant']=='physical' and a['seed']==b['seed']==q.SEED and
            a['source_sha256']==b['source_sha256']==m['sha256'] and
            a['decoded']==b['decoded']==[dict(samples=m['samples'],sha256=m['decoded_sha256'])] and
            a['production_calls']==b['production_calls']==a['calls'] and len(a['calls'])==1 and 'best_of' not in a['calls'][0]):
        raise ValueError('Uncontrolled recognition pair')
    failures=[]
    last=0
    for w in b['windows']:
        start,end=w['start_sample'],w['end_sample']
        if not (type(start) is int and type(end) is int and start==last and start<end<=m['samples'] and end-start<=30*q.RATE and w['options']==a['calls'][0]):
            raise ValueError('Invalid window coverage or options')
        last=end
    if last!=m['samples'] or len(b['windows'])<2:
        raise ValueError('Incomplete physical coverage')
    for r in (a,b):
        edits,marker=q.summarize(r['segments'],m)
        if (edits,marker)!=(r['word_errors'],r['marker_ok']):
            raise ValueError('Metrics disagree with native output')
        if not marker or r['warnings'] or r['language']!='en':
            failures.append(r['variant']+': marker, warnings or language')
        if not q.scope_pass(r['scope_before'],r['scope_after']) or not 0<r['peak_rss_bytes']<=q.RSS_CAP:
            failures.append(r['variant']+': resource scope')
        if not math.isfinite(r['elapsed_seconds']) or r['elapsed_seconds']<=0:
            raise ValueError('Invalid elapsed time')
    if a['scope_before']['group']==b['scope_before']['group']:
        failures.append('Workers not in separate scopes')
    for k,v in q.LIMITS.items():
        if b['word_errors'][k]>min(v,a['word_errors'][k]):
            failures.append(k+': fidelity regression')
    speed=1-b['elapsed_seconds']/a['elapsed_seconds']
    if speed<.15 or a['compression_failures']<=0:
        failures.append('Original fallback pressure or speed criterion failed')
    return dict(screen_pass=not failures,failures=failures,speedup_fraction=speed,
                errors={r['variant']:r['word_errors'] for r in (a,b)},
                semantic_quality='unreviewed',release_approval=False)


def run(work,evidence):
    from qa_asr_retry_pressure import worker_imports,profile
    resource,ct,app,digest,sha256,checkpoint,_=worker_imports()
    assert os.environ.get('HF_HUB_OFFLINE')=='1' and os.environ.get('LINKSCRIBE_DEVICE')=='cpu'
    m=json.loads((evidence/'prefix.json').read_text(encoding='utf-8'))
    path=work/'prefix.wav'
    assert sha256(path)==m['sha256']==q.PREFIX_SHA
    before=q.scope()
    engine=app._whisper_model('small')
    original,decode=engine.transcribe,app._decode_bounded_audio
    calls,decoded,events,messages=[],[],[],[]
    class Capture(logging.Handler):
        def emit(self,record): messages.append(record.getMessage())
    logger=logging.getLogger('faster_whisper'); handler=Capture(); oldlevel=logger.level
    logger.setLevel(logging.DEBUG); logger.addHandler(handler)
    def observed(audio,**kwargs):
        if 'best_of' in kwargs or kwargs.get('vad_filter') is not False or kwargs.get('condition_on_previous_text') is not False:
            raise ValueError('Production recognition options changed')
        calls.append(dict(kwargs))
        return physical(original,audio,kwargs,events,app._bounded_asr_interval,digest)
    def observed_decode(*args,**kwargs):
        audio=decode(*args,**kwargs)
        decoded.append(dict(samples=len(audio),sha256=digest(audio)))
        return audio
    engine.transcribe,app._decode_bounded_audio=observed,observed_decode
    ct.set_random_seed(q.SEED); start=time.monotonic()
    try:
        result=app._recognize(path,'en','small')
        elapsed=time.monotonic()-start
    finally:
        engine.transcribe,app._decode_bounded_audio=original,decode
        logger.removeHandler(handler); logger.setLevel(oldlevel)
    edits,marker=q.summarize(result.segments,m)
    checkpoint(evidence/'physical.json',dict(variant='physical',seed=q.SEED,source_sha256=m['sha256'],decoded=decoded,
        production_calls=calls,windows=events,segments=result.segments,warnings=result.warnings,language=result.language,
        elapsed_seconds=elapsed,word_errors=edits,marker_ok=marker,scope_before=before,scope_after=q.scope(),
        peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        compression_failures=sum(v for k,v in profile(messages)['threshold_failure_messages'].items() if k.startswith('Compression ratio:')),
        native_messages=messages))


if __name__=='__main__':
    if sys.argv[1:]==['preflight']:
        raise SystemExit(q.main(['preflight']))
    phase,work,evidence=sys.argv[1:]
    work,evidence=Path(work),Path(evidence)
    if phase=='physical':
        run(work,evidence)
    elif phase=='compare':
        from smoke_real_asr_quality import checkpoint
        load=lambda n:json.loads((evidence/(n+'.json')).read_text(encoding='utf-8'))
        result=compare(load('baseline'),load('physical'),load('prefix'))
        checkpoint(evidence/'comparison.json',result)
        print(json.dumps(result)); raise SystemExit(int(not result['screen_pass']))
    else:
        raise SystemExit(q.main([phase,str(work),str(evidence)]))
