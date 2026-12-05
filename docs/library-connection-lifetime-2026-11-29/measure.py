import gc, os, sqlite3, sys, tempfile
from pathlib import Path
import library
with tempfile.TemporaryDirectory() as directory:
    library.DB_FILE = Path(directory) / 'library.sqlite3'
    library.save('a','upload','Greek','el','speech',[{'start':0,'end':1,'text':'Καλημέρα κόσμε'}])
    gc.collect()
    gc.disable()
    before=len(os.listdir('/proc/self/fd'))
    for i in range(100):
        assert library.list_page('ΚΑΛΗΜΈΡΑ')['items'][0]['id']=='a'
    after=len(os.listdir('/proc/self/fd'))
    gc.enable()
    gc.collect()
    print(f'100 searches: before={before}, after={after}, after GC={len(os.listdir("/proc/self/fd"))}')
