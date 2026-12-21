import copy
import hashlib

import numpy as np
import pytest

from qa_asr_safe_native import CASES, RATE, call_plan, compare, noisy_pcm


def test_noise_changes_digital_gap_but_keeps_sample_count():
    x=np.r_[np.full(20*RATE,1000,np.int16),np.zeros(RATE,np.int16),np.full(20*RATE,1000,np.int16)]
    y=noisy_pcm(x,173); assert len(y)==len(x) and y.dtype==x.dtype
    assert np.array_equal(y,noisy_pcm(x,173)) and not (y==0).any()
    d=lambda a:hashlib.sha256(a.tobytes()).hexdigest()
    assert call_plan(x.astype(np.float32)/32768,'en',d)['admitted']
    assert not call_plan(y.astype(np.float32)/32768,'en',d)['admitted']


def edits(ref,actual):
    n=int(ref!=actual)
    return dict(word_errors=n,substitutions=n,deletions=0,insertions=0)


def pair():
    specs={}; a=dict(variant='baseline',seed=173,scope_before={'group':'a'},scope_after={},peak_rss_bytes=100,cases={})
    b=copy.deepcopy(a); b.update(variant='candidate',scope_before={'group':'b'})
    for name in CASES:
        lang='el' if name=='el' else 'en'; n=40*RATE
        full=dict(samples=n,sha256='full'); window=dict(samples=n//2,sha256='half')
        admitted=name!='en_noise'; calls=[window,window] if admitted else [full]
        specs[name]=dict(sha256=name,samples=n,decoded_sha256='full',reference='word',language=lang,plan=dict(admitted=admitted,calls=calls))
        opts=dict(language=lang); seg=[dict(start=1.,end=2.,text='word')]
        case=dict(source_sha256=name,decoded=[full],production=[opts],calls=[dict(full,options=opts)],segments=seg,language=lang,warnings=[],edits=edits('word','word'),elapsed_seconds=1.)
        a['cases'][name]=case; b['cases'][name]=copy.deepcopy(case)
        b['cases'][name]['calls']=[dict(c,options=opts) for c in calls]
    return a,b,specs


def check(a,b,s): return compare(a,b,s,edits,lambda a,b:True,1000,173)


def test_pair_is_development_only():
    a,b,s=pair(); result=check(a,b,s); assert result['screen_pass'] and not result['release_approval']


@pytest.mark.parametrize('kind',['calls','source','metric','time','missing'])
def test_inconsistent_evidence_rejected(kind):
    a,b,s=pair(); c=b['cases']['en']
    if kind=='calls': c['calls'].pop()
    if kind=='source': c['source_sha256']='bad'
    if kind=='metric': c['edits']['word_errors']=5
    if kind=='time': c['segments'][0]['end']=100
    if kind=='missing': b['cases'].pop('el')
    with pytest.raises(ValueError): check(a,b,s)


def test_fidelity_and_fallback_regression_rejected():
    a,b,s=pair(); b['cases']['el']['segments'][0]['text']='wrong'; b['cases']['el']['edits']=edits('word','wrong')
    b['cases']['en_noise']['segments'][0]['start']=1.5
    r=check(a,b,s); assert not r['screen_pass'] and len(r['failures'])==2
