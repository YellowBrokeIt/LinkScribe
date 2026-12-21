import copy
import numpy as np
import pytest
from asr_targeted_recovery import RATE, MAX_TOTAL, plan, proposals, hypothetical


def pcm(*islands, duration=70):
    a=np.zeros(duration*RATE,np.float32)
    for x,y in islands: a[int(x*RATE):int(y*RATE)]=.001
    return a


def cue(a,b,t='Five words in a sentence'):
    return dict(start=a,end=b,text=t)


def test_recovery_isolated_and_projected():
    audio=pcm((0,4),(7,10),(12,16),(18,21),(25,28))
    rows=[cue(0,4),cue(7,21)]
    original=copy.deepcopy(rows); raw=audio.tobytes(); calls=[]
    def recognize(crop,lang):
        calls.append((len(crop),lang)); crop[:]=0
        return [cue(.5,1.5,'Proposed text')]
    p=proposals(audio,rows,'en',recognize)
    assert calls==[(14*RATE,'en'),(3*RATE,'en')]
    assert [x['window'].replace for x in p]==[(1,),()]
    assert hypothetical(rows,p)==[rows[0],cue(7.5,8.5,'Proposed text'),cue(25.5,26.5,'Proposed text')]
    assert rows==original and audio.tobytes()==raw


def test_expand_to_whole_sound_groups():
    a=pcm((0,4),(6,11),(14,20))
    w=plan(a,[cue(0,4),cue(7,19)],'el')
    assert [(x.start,x.end,x.replace) for x in w]==[(6*RATE,20*RATE,(1,))]


def test_no_overlap_with_any_other_cue():
    a=pcm((0,4),(6,11),(14,20))
    assert not plan(a,[cue(0,4),cue(7,19),cue(19.5,20,'other words')],'en')
    assert not plan(a,[cue(0,4),cue(6,6.1),cue(14,20)],'en')


def test_budget_and_no_arbitrary_cut():
    a=pcm((0,4),(6,26),(28,48),(50,69))
    w=plan(a,[cue(0,4)],'el')
    assert [(x.start//RATE,x.end//RATE) for x in w]==[(6,26),(28,48)]
    assert sum(x.end-x.start for x in w)<=MAX_TOTAL
    assert not plan(pcm((0,4),(6,39)),[cue(0,4)],'en')


@pytest.mark.parametrize('lang',['auto','fr',None])
def test_unsupported_language(lang):
    assert not plan(pcm((0,4),(6,11)),[cue(0,4)],lang)


def test_continuous_noise_and_music_do_not_imply_speech():
    a=pcm((0,4),(6,11))
    a[a==0]=np.nextafter(np.float32(0),np.float32(1))
    assert not plan(a,[cue(0,4)],'en')
    assert not plan(pcm((0,69)),[cue(0,4)],'en')
    assert not plan(pcm((0,4),(6,11)),[cue(0,4),cue(6,11)],'en')


@pytest.mark.parametrize('bad',[None,[],[cue(-1,1)],[cue(0,6)], [cue(1,2),cue(0,1)],
    [cue(0,1,' ')],[cue(False,1)],[cue(0,float('nan'))],[cue(0,1,'\ud800')]])
def test_bad_native_result_leaves_original(bad):
    rows=[cue(0,4)]
    p=proposals(pcm((0,4),(6,11)),rows,'en',lambda *_:bad)
    assert len(p)==1 and p[0]['error'] and not p[0]['segments']
    assert hypothetical(rows,p)==rows


def test_exception_does_not_retry_or_discard_other_proposals():
    calls=[]
    def f(a,lang):
        calls.append(len(a))
        if len(calls)==1: raise RuntimeError('native failure')
        return [cue(0,1)]
    rows=[cue(0,4)]
    p=proposals(pcm((0,4),(6,11),(14,20)),rows,'el',f)
    assert len(calls)==2 and p[0]['error']=='RuntimeError' and not p[1]['error']
    assert hypothetical(rows,p)==rows+[cue(14,15)]


def test_exact_pcm_roundtrip_and_reject_nonquantized(tmp_path):
    from qa_asr_targeted_recovery import read_pcm, write_pcm
    raw=np.array([-32768,-1,0,1,32767],np.float32)/32768
    path=tmp_path/'crop.wav'
    write_pcm(path,raw)
    assert read_pcm(path).tobytes()==raw.tobytes()
    with pytest.raises(AssertionError): write_pcm(tmp_path/'bad.wav',np.array([.001],np.float32))


def test_native_screen_does_not_approve_extra_errors_or_hallucination():
    from qa_asr_targeted_recovery import screen
    base=dict(word_errors=2,substitutions=0,deletions=2,insertions=0)
    better=dict(word_errors=1,substitutions=0,deletions=1,insertions=0)
    row=dict(baseline_edits=base,hypothetical_edits=better,baseline=[],hypothetical=[],proposals=[])
    cases={k:copy.deepcopy(row) for k in ('en','el','en_noise')}
    cases['en_noise']['hypothetical_edits']=base
    controls=[dict(error='NoSpeech'),dict(error='NoSpeech')]
    assert screen(cases,controls)['screen_pass'] and not screen(cases,controls)['release_approval']
    assert not screen(cases,[dict(error=None),dict(error='NoSpeech')])['screen_pass']
    cases['en']['proposals']=[dict(error='AssertionError')]
    assert not screen(cases,controls)['screen_pass']
    cases['en']['proposals']=[]
    cases['el']['hypothetical_edits']=dict(better,substitutions=1)
    assert not screen(cases,controls)['screen_pass']
