from copy import deepcopy

import pytest
from qa_asr_fanout_prefix import (CAP, FIRST, FILLER, PREFIX_SHA, RATE,
                                  compare, prefix_plan, summarize, words)


def pair():
    m = dict(sha256=PREFIX_SHA, historical_input_match=True, samples=2729273,
             seconds=2729273/RATE, repeats=14, decoded_sha256='pcm',
             reference=words(' '.join([FIRST]+[FILLER]*14)), marker=['harbor','lighthouse'])
    segments = [dict(start=3, end=9, text=FIRST), dict(start=9, end=170, text=' '.join([FILLER]*14))]
    edits, marker = summarize(segments,m)
    before = dict(group='/baseline', limit=CAP, swap_limit=0, peak=1000,
                  events=dict(max=0,oom=0,oom_kill=0), quota=400000, period=100000)
    a = dict(variant='baseline',seed=173,source_sha256=PREFIX_SHA,
             decoded=[dict(samples=m['samples'],sha256='pcm')],production_calls=[dict(language='en', beam_size=5)],
             calls=[dict(language='en',beam_size=5)],segments=segments,word_errors=edits,marker_ok=marker,
             language='en',warnings=[],scope_before=before,scope_after={**before,'peak':2000},
             peak_rss_bytes=2000,elapsed_seconds=100,compression_failures=30)
    b = deepcopy(a)
    b.update(variant='fanout3',elapsed_seconds=80,calls=[dict(language='en',beam_size=5,best_of=3)])
    b['scope_before']['group']=b['scope_after']['group']='/candidate'
    return a,b,m


def test_frozen_quality_screen_pass_and_bounds():
    a,b,m=pair()
    assert compare(a,b,m)['screen_pass']
    assert prefix_plan(48000,176000)==(15,2736000)


@pytest.mark.parametrize('bad', ['source','timing','metrics','decoder','pcm','cpu','oom','same_group','speed','omission','wrong_history'])
def test_rejects_bad_candidate(bad):
    a,b,m=pair()
    if bad=='source': b['source_sha256']='other'
    elif bad=='timing': b['segments'][1]['end']=171
    elif bad=='metrics': b['word_errors']['errors']=1
    elif bad=='decoder': b['calls'][0]['best_of']=1
    elif bad=='pcm': b['decoded'][0]['sha256']='other'
    elif bad=='cpu': b['scope_after']['quota']=500000
    elif bad=='oom': b['scope_after']['events']['oom']=1
    elif bad=='same_group': b['scope_before']['group']=b['scope_after']['group']='/baseline'
    elif bad=='speed': b['elapsed_seconds']=90
    elif bad=='omission':
        b['segments'][1]['text']=' '.join([FILLER]*13)
        b['word_errors'],b['marker_ok']=summarize(b['segments'],m)
    elif bad=='wrong_history': m['historical_input_match']=False
    if bad in ('source','timing','metrics','decoder','pcm'):
        with pytest.raises(ValueError): compare(a,b,m)
    else:
        assert not compare(a,b,m)['screen_pass']
