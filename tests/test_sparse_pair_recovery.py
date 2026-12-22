from copy import deepcopy
import json
import numpy as np
import pytest
from sparse_pair_recovery import RATE, extend_windows, propose_pair
from sparse_word_evidence import word_interval, project_word_evidence


def row(a,b,t):
    return dict(start=a,end=b,text=t)


def case():
    rows = [row(0,9,'earlier'),row(10,21,'The world changed.'),row(21,23,'Yes.'),row(24,25,'later')]
    window = extend_windows(rows,[dict(index=1,start=8*RATE,stop=23*RATE)],30*RATE)[0]
    raw = [dict(row(11.,13.4,' The world changed.'), words=[
        dict(word=' The',start=11.,end=11.6),dict(word=' world',start=11.6,end=12.4),
        dict(word=' changed.',start=12.4,end=13.4)]),
        dict(row(13.5,14.4,' Yes.'),words=[dict(word=' Yes.',start=13.5,end=14.4)])]
    result = dict(status='accepted', language='en', info=dict(transcription_options=dict(word_timestamps=True)),
        raw_segments=raw,segments=[row(r['start'],r['end'],r['text'].strip()) for r in raw])
    return rows,window,result


def test_joint_shift_is_literal_atomic_and_bounded():
    rows,w,result=case(); before=deepcopy((rows,w,result))
    assert w == dict(index=1,start=8*RATE,stop=25*RATE,pair_index=2)
    assert propose_pair(rows,w,result,'en') == [row(19,21.4,'The world changed.'),row(21.5,22.4,'Yes.')]
    assert (rows,w,result)==before


@pytest.mark.parametrize('bad',['changed','duplicate','missing','overlap','outside','early','edge','other','wrong_language','no_words','rejected','neighbor','gap','long','same','bool'])
def test_reject_unsafe_joint_shift(bad):
    rows,w,r=case(); raw=r['raw_segments']; public=r['segments']
    if bad=='changed': raw[1]['words'][0]['word']=' No.'
    elif bad=='duplicate': raw.append(deepcopy(raw[1]))
    elif bad=='missing': public.pop()
    elif bad=='overlap': raw[1]['start']=public[1]['start']=raw[1]['words'][0]['start']=13.3
    elif bad=='outside': raw[1]['end']=public[1]['end']=raw[1]['words'][0]['end']=15.1
    elif bad=='early': raw[0]['end']=public[0]['end']=raw[0]['words'][-1]['end']=13.
    elif bad=='edge': w['stop']=int(22.5*RATE)
    elif bad=='other': public.append(row(12,13,'unmatched'))
    elif bad=='wrong_language': r['language']='el'
    elif bad=='no_words': r['info']['transcription_options']['word_timestamps']=False
    elif bad=='rejected': r['status']='rejected'
    elif bad=='neighbor': rows[3]['start']=22.3
    elif bad=='gap': rows[2]['start']=21.6
    elif bad=='long': rows[2]['end']=26
    elif bad=='same': rows[2]['text']=rows[1]['text']
    elif bad=='bool': raw[1]['words'][0]['start']=True
    assert propose_pair(rows,w,r,'en') is None


def test_crop_extension_never_overlaps_or_exceeds_budget():
    rows,w,_=case(); initial=[dict(index=1,start=8*RATE,stop=23*RATE),dict(index=3,start=24*RATE,stop=30*RATE)]
    assert extend_windows(rows,initial,30*RATE)==initial
    assert 'pair_index' not in extend_windows([row(0,24,'a'),row(24,28,'b')],[dict(index=0,start=0,stop=26*RATE)],30*RATE)[0]


def test_live_binary64_matches_serialized_evidence():
    rows,w,r=case()
    for seg in r['raw_segments']:
        for item in [seg]+seg['words']:
            for k in ('start','end'):
                item[k]=np.float64(item[k])
    before=deepcopy(r)
    assert propose_pair(rows,w,r,'en')==propose_pair(rows,w,json.loads(json.dumps(r)),'en')
    assert propose_pair(rows,w,r,'en') is not None
    assert r==before
    assert type(word_interval(r,rows[1]['text'],17)[0]) is float


@pytest.mark.parametrize('bad',[np.float64(float('nan')),np.float64(float('inf')),np.bool_(True),np.float32(11),True,'11'])
def test_native_scalars_fail_closed(bad):
    rows,w,r=case();r['raw_segments'][0]['words'][0]['start']=bad
    assert project_word_evidence(r,rows[1]['text'],17) is None
