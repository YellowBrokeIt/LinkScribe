import json, tempfile, time, resource
from pathlib import Path
import library
with tempfile.TemporaryDirectory() as d:
    library.DB_FILE = Path(d) / 'test.sqlite3'
    for i in range(250):
        source=[{'start': j*2, 'end':j*2+1, 'text': f'Owned original recording number {i}, segment {j}.'} for j in range(100)]
        el=[{**s,'text':f'Ελληνικό κείμενο αριθμός {i}, μέρος {j}.'} for j,s in enumerate(source)]
        en=[{**s,'text':f'Separate English rendering number {i}, segment {j}.'} for j,s in enumerate(source)]
        if i==0: el[0]['text']='Μοναδική φράση αναζήτησης'
        library.save(f'{i:032x}', 'uploaded:owned.wav',f'Record {i}', 'en', 'saved',source,{'el':el,'en':en})
    report={'records':250,'segments_per_record':100,'database_bytes':library.DB_FILE.stat().st_size}
    for query, n in [('ΑΝΥΠΑΡΚΤΟ',0),('ΜΟΝΑΔΙΚΗ ΦΡΑΣΗ',1),('Owned original',50),('ΕΛΛΗΝΙΚΟ ΚΕΙΜΕΝΟ',50)]:
        times=[]
        for _ in range(3):
            t=time.perf_counter(); result=library.list_items(query);times.append(round(time.perf_counter()-t,4));assert len(result)==n,(query,len(result))
        report[query]=times
    report['process_peak_rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(report,ensure_ascii=False))
