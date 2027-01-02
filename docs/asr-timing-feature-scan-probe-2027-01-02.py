import ast, sys, time, resource
import numpy as np
source=ast.parse(open(sys.argv[1]).read())
fn=next(x for x in source.body if isinstance(x,ast.FunctionDef) and x.name=='align_fixed_segments')
check=next(x for x in fn.body if isinstance(x,ast.Expr) and isinstance(x.value,ast.Call) and isinstance(x.value.func,ast.Name) and x.value.func.id=='_require' and isinstance(x.value.args[1],ast.Constant) and x.value.args[1].value=='Incomplete or invalid full frontend')
code=compile(ast.Expression(check.value.args[0]),sys.argv[1],'eval')
# 2 hours, 10 ms hop, 128 mel bins. Real matrix and real finite checks.
# Only this validation expression is run, not the native recognizer.
features=np.full((128,720001),0.125,dtype=np.float32)
class Native: n_mels=128
native=Native(); audio=range(115200000); hop=160
original=np.isfinite; calls=[]
def observe(x):
    calls.append(x.size)
    return original(x)
np.isfinite=observe
for bad in (False,True):
    if bad: features[-1,-1]=float('nan')
    calls.clear(); t=time.monotonic(); result=eval(code); elapsed=time.monotonic()-t
    print(dict(bad=bad,result=result,elapsed_s=round(elapsed,4),max_elements=max(calls),checked=sum(calls),calls=len(calls)),flush=True)
    assert result is (not bad)
print('peak_rss_kib',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
