import importlib.util, json, sys, time
import numpy as np
spec=importlib.util.spec_from_file_location('review',sys.argv[1]); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
audio=np.full(7200*mod.RATE,0.001,np.float32)
rows=[dict(start=i*2,end=i*2+2,text='Repeated phrase.') for i in range(4)]
orig=np.isfinite; count=0; max_size=0

def observe(x,*a,**kw):
    global count,max_size
    count+=1; max_size=max(max_size,x.size)
    return orig(x,*a,**kw)
np.isfinite=observe
for bad in (False,True):
    audio[-1]=np.nan if bad else 0.001
    count=max_size=0
    start=time.perf_counter(); result=mod.review_warning(audio,rows,no_speech_scores=[0.99]*4); elapsed=time.perf_counter()-start
    print(json.dumps(dict(samples=audio.size,bytes=audio.nbytes,invalid_tail=bad,seconds=round(elapsed,4),finite_checks=count,max_check_samples=max_size,warning=result)),flush=True)
