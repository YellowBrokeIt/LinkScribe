import hashlib, importlib.util, json, os, resource, sys, time, zipfile
from pathlib import Path
ROOT = Path('/tmp/lswork/source/LinkScribe')
sys.path.insert(0,str(ROOT))
import library
import library_backup as candidate
path = Path('/tmp/lswork/restore-large.zip')
count=60000
if sys.argv[1]=='prepare':
    digest=hashlib.sha256(); size=0
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as z:
        with z.open('transcripts.json','w') as stream:
            def write(raw):
                global size
                digest.update(raw); size+=len(raw); stream.write(raw)
            write(b'{"format":"linkscr-transcript-library","version":2,"records":[')
            for i in range(count):
                row={'id':f'{i:032x}', 'source':'uploaded:fixture.wav','title':f'Συνάντηση {i}', 'language':'el','method':'fixture','created_at':10,'updated_at':11,'segments':[{'start':0,'end':1.25,'text':('Γεια σου Bitcoin! ' * 10) + f' {i}', 'speaker':'Α'}], 'translations':{'en':[{'start':0,'end':1.25,'text':'Hello Bitcoin! '*10+str(i)}]}, 'summary':{'summary':'Greeting','key_points':['Hello'],'chapters':[{'start':0,'title':'Αρχή'}]}}
                if i: write(b',')
                write(json.dumps(row,ensure_ascii=False,separators=(',',':')).encode())
            write(b']}')
        z.writestr('manifest.json',json.dumps({'format':candidate.FORMAT,'version':2,'records':count,'sha256':digest.hexdigest()}))
    print(json.dumps({'count':count,'payload_bytes':size,'archive_bytes':path.stat().st_size,'payload_sha256':digest.hexdigest(),'zip_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})); sys.exit()
mode=sys.argv[1]
mod=candidate
if mode=='parent':
    spec=importlib.util.spec_from_file_location('parent_backup','/tmp/lswork/parent_library_backup.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
library.DB_FILE=Path('/tmp/lswork')/f'memory-{mode}-{os.getpid()}.sqlite3'
peak_before=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
start=time.perf_counter()
with path.open('rb') as f: result=mod.restore_backup_file(f)
sec=time.perf_counter()-start
peak_after=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
assert result=={'total':count,'imported':count,'already_present':0}
assert library.get('0'*32)['title']=='Συνάντηση 0'
assert library.get(f'{count-1:032x}')['segments'][0]['text'].endswith(str(count-1))
h=hashlib.sha256()
with library._transaction() as db:
    for row in db.execute('SELECT * FROM transcripts ORDER BY id'):
        h.update(json.dumps(dict(row),ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()+b'\n')
    assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
print(json.dumps({'mode':mode,'result':result,'peak_rss_before_kib':peak_before,'peak_rss_after_restore_kib':peak_after,'elapsed_seconds':round(sec,3),'row_sha256':h.hexdigest(),'db_bytes':library.DB_FILE.stat().st_size}))
for p in library.DB_FILE.parent.glob(library.DB_FILE.name+'*'): p.unlink()
