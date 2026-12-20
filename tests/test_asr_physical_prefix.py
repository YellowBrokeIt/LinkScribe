import copy
from dataclasses import dataclass
import hashlib
from types import SimpleNamespace
import numpy as np
import pytest
import qa_asr_physical_prefix as p
import qa_asr_fanout_prefix as q

@pytest.mark.parametrize('length',[1,319,320,480001,960001])
def test_coverage(length):
    audio=np.ones(length,dtype=np.float32)
    spans=p.partition(audio)
    assert spans[0][0]==0 and spans[-1][1]==length
    assert all(0<b-a<=30*q.RATE for a,b in spans)
    assert all(x[1]==y[0] for x,y in zip(spans,spans[1:]))
    assert np.array_equal(np.concatenate([audio[a:b] for a,b in spans]),audio)

def test_pause_and_native_projection():
    audio=np.r_[np.ones(4*q.RATE),np.zeros(q.RATE),np.ones(5*q.RATE)]
    assert p.partition(audio)==[(0,72000),(72000,160000)]
    @dataclass
    class S:
        start:float
        end:float
        text:str
    inputs=[]
    def native(samples,**options):
        inputs.append((len(samples),options))
        return (s for s in [S(.1,.8,'speech')]),SimpleNamespace(language='en')
    events=[]; opts=dict(language='en',vad_filter=False,condition_on_previous_text=False)
    gen,info=p.physical(native,audio,opts,events,lambda a,b,d:(a,min(b,d)),lambda x:hashlib.sha256(x.tobytes()).hexdigest())
    assert [(s.start,s.end) for s in gen]==[(.1,.8),(4.6,5.3)]
    assert inputs==[(72000,opts),(88000,opts)] and len(events)==2
    assert events[1]['segments']==[dict(start=.1,end=.8,text='speech')]

@pytest.mark.parametrize('audio',[np.zeros(0),np.zeros((2,2)),np.array([np.nan])])
def test_bad_audio(audio):
    with pytest.raises(ValueError): p.partition(audio)

def records():
    ref=q.words(' '.join([q.FIRST]+[q.FILLER]*14)); n=2729273
    m=dict(sha256=q.PREFIX_SHA,historical_input_match=True,samples=n,seconds=n/q.RATE,repeats=14,reference=ref,marker=['harbor','lighthouse'],decoded_sha256='pcm')
    scope=dict(group='a',limit=q.CAP,swap_limit=0,peak=100,events=dict(max=0,oom=0,oom_kill=0),quota=400000,period=100000)
    opts=dict(language='en',vad_filter=False,condition_on_previous_text=False)
    seg=[dict(start=0.,end=8.,text=' '.join(ref[:7])),dict(start=8.,end=160.,text=' '.join(ref[7:]))]
    a=dict(variant='baseline',seed=q.SEED,source_sha256=q.PREFIX_SHA,decoded=[dict(samples=n,sha256='pcm')],production_calls=[opts],calls=[opts],segments=seg,word_errors=q.summarize(seg,m)[0],marker_ok=True,warnings=[],language='en',scope_before=scope,scope_after=scope,peak_rss_bytes=100,elapsed_seconds=100,compression_failures=28)
    b=copy.deepcopy(a); b.update(variant='physical',elapsed_seconds=80,windows=[dict(start_sample=i,end_sample=min(i+480000,n),options=opts) for i in range(0,n,480000)])
    b['scope_before']['group']='b'
    return a,b,m

def test_comparator_accepts_only_controlled_pair():
    a,b,m=records(); assert p.compare(a,b,m)['screen_pass']
    b['elapsed_seconds']=90; assert not p.compare(a,b,m)['screen_pass']
    b['elapsed_seconds']=80; b['segments'][1]['text']=' '.join(m['reference'][10:]); b['word_errors']=q.summarize(b['segments'],m)[0]
    assert not p.compare(a,b,m)['screen_pass']

@pytest.mark.parametrize('mutation',['gap','options','source','metric','scope'])
def test_rejects_bad_evidence(mutation):
    a,b,m=records()
    if mutation=='gap': b['windows'][1]['start_sample']+=1
    if mutation=='options': b['windows'][0]['options']={'best_of':3}
    if mutation=='source': b['source_sha256']='bad'
    if mutation=='metric': b['word_errors']['errors']=4
    if mutation=='scope':
        b['scope_before']['group']='a'; assert not p.compare(a,b,m)['screen_pass']; return
    with pytest.raises(ValueError): p.compare(a,b,m)
