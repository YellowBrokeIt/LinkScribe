import argparse,hashlib,importlib.util,json,os,copy
from types import SimpleNamespace
from pathlib import Path

def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
parser=argparse.ArgumentParser(description="Replay exact prior native Marian responses; no model inference.")
parser.add_argument('--parent', type=Path, required=True)
parser.add_argument('--baseline', type=Path, required=True)
parser.add_argument('--context-two', type=Path, required=True)
parser.add_argument('--context-three', type=Path, required=True)
args=parser.parse_args()
root=Path(__file__).resolve().parents[2]
candidate_path=root/'marian_translation.py'
expected={args.parent:'5de63b99bb3383a59527a7d33775a066745a1806ef973d4d8e74db28ca7aa22f',
          candidate_path:'ccb166ba5a6361fe6c16c93d96821e58b73ca64b26b35d899e88020542118639',
          args.baseline:'5cbbff5eb2d6fc285ccdfa6f18f3d03b580720b6f0969fe3fb6e2b1648b46f4a',
          args.context_two:'f15817e1b66d6b9e7f81843d4cac8470568506931d3b685b975bed82b95598ad',
          args.context_three:'cb855a0cb8ca83d53e217d4cb205822b905285d09924b5fa482d029c62e8f3e3'}
for path,digest in expected.items():
 assert hashlib.sha256(path.read_bytes()).hexdigest()==digest, path
parent=load('parent',args.parent);candidate=load('candidate',candidate_path)
base=json.loads(args.baseline.read_text())
for window in [2,3]:
 data=json.loads((args.context_two if window==2 else args.context_three).read_text())
 os.environ['LINKSCRIBE_MARIAN_CONTEXT_TRIAL']=str(window)
 for baseline,case in zip(base['cases'],data['cases']):
  baseline_requests=[r for r in baseline['requests'] if r['kind']=='inference']; native_requests=[r for r in case['requests'] if r['kind']=='inference']
  def build(rows):
   by_text={};by_tokens={}
   for r in rows:
    for s,t,h in zip(r['request']['source_texts'],r['request']['source_tokens'],r['response_tokens']):
     by_text[s]=t;by_tokens[tuple(t)]=h
   return by_text,by_tokens
  native_text,native_tokens=build(native_requests);base_text,base_tokens=build(baseline_requests)
  text_tokens={**base_text,**native_text}; token_text={tuple(t):s for s,t in text_tokens.items()}
  class Tok:
   def encode(self,text,out_type=str):return text_tokens.get(text.strip(),text.strip().split())
   def decode(self,tokens):return ''.join(tokens).replace('▁',' ').strip()
  tok=Tok();source=copy.deepcopy(case['segments']);
  def replay(m,guarded):
   calls=[];rec=0;recover=[]
   def infer(tokens,**options):
    nonlocal rec
    assert options==native_requests[0]['request']['options'],options
    if rec<len(native_requests) and tokens==native_requests[rec]['request']['source_tokens']:
     rec+=1;calls.append(('context', [token_text[tuple(t)] for t in tokens])); return [SimpleNamespace(hypotheses=native_tokens[tuple(t)]) for t in tokens]
    assert guarded, (rec,tokens)
    assert all(tuple(t) in base_tokens for t in tokens),tokens
    values=[token_text[tuple(t)] for t in tokens];recover.extend(values);calls.append(('fallback',values));return [SimpleNamespace(hypotheses=base_tokens[tuple(t)]) for t in tokens]
   m._load_model=lambda *args: (SimpleNamespace(translate_batch=infer),tok,tok)
   output=m.translate_segments(source,'en','el')
   assert rec==len(native_requests); assert source==case['segments'];return output,calls,recover
  old,oldcalls,_=replay(parent,False); assert old==case['translation'],(window,case['id'],old,case['translation'])
  new,newcalls,restored=replay(candidate,True)
  print('mode',window,case['id'],'context matches',len(native_requests),'fallback calls',len(newcalls)-len(oldcalls),'fallback sentences',len(restored))
  for s in restored:print(' ',s)
  if case['id']=='long-en-el-community-archive':
   t=new[0]['text'];assert 'Ο ομιλητής το είχε διαβάσει' in t
   assert 'Η συνάντηση έληξε χωρίς έγκριση' in t
   assert '.Αντέγραφε' not in t
  else:assert new==old
  assert [dict(x,text='') for x in new]==[dict(x,text='') for x in old]
print('All exact-context native replay and baseline constituent recovery checks passed')
