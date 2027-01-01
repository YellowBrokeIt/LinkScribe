import ast, asyncio, hashlib, math, re, threading, sqlite3, types
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from fastapi import FastAPI, Request, HTTPException
from fastapi.testclient import TestClient
from starlette.concurrency import run_in_threadpool
import pytest, library, library_backup
from source_highlights import select_highlights
from copy import deepcopy

ID='a'*32; SOURCE='uploaded:αρχικό.wav'; OTHER='uploaded:άλλο.wav'; SEG=[{'start':0.,'end':2.,'text':'Keep the original recording.'}]; FP=hashlib.sha256(SOURCE.encode()).hexdigest()
NAMES={'_check_browser_origin','_validate_generated_json','_source_fingerprint','_check_source_fingerprint','edit_library_item','_decode_and_apply_library_edit','_apply_library_edit','_fingerprint_options','_generation_source','_generate_saved_enhancement','generate_library_enhancement','create_library_highlights'}

@pytest.fixture
def site(tmp_path,monkeypatch):
    monkeypatch.setattr(library,'DB_FILE',tmp_path/'saved.sqlite3')
    library.save(ID,SOURCE,'Original','en','saved',SEG)
    revision=library.get(ID)['updated_at']
    def replace():
        with sqlite3.connect(library.DB_FILE) as db: db.execute('UPDATE transcripts SET source=? WHERE id=?',(OTHER,ID))
    app=FastAPI()
    ns=dict(globals(),app=app,lock=threading.RLock(),jobs={},JOB_ID_RE=re.compile('[a-f0-9]{32}'),_saved_generation_slot=threading.BoundedSemaphore(1),_refresh_completed_job=lambda *a:None,_release_audio_models=lambda:None,EnhancementError=RuntimeError)
    with ThreadPoolExecutor(max_workers=1) as pool:
        ns['pool']=pool
        tree=ast.parse(Path('app.py').read_text());tree.body=[node for node in tree.body if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name in NAMES]
        exec(compile(tree,'app.py','exec'),ns)
        with TestClient(app) as client: yield client,revision,replace,ns

def call(client,kind,revision,fingerprint=FP):
    base=f'/api/library/{ID}'
    if kind=='edit': return client.put(base,json={'title':'New title','segments':SEG,'expected_updated_at':revision,'source_fingerprint':fingerprint})
    return client.post(base+('/highlights' if kind=='highlight' else '/generate/en'),params={'expected_updated_at':revision,'source_fingerprint':fingerprint})

@pytest.mark.parametrize('kind',['edit','highlight','generate'])
def test_stale_source(site,kind):
    client,revision,replace,ns=site; replace();before=library.get(ID)
    r=call(client,kind,revision);assert r.status_code==409,r.text
    assert library.get(ID)==before

@pytest.mark.parametrize('kind',['edit','highlight','generate'])
def test_correct_source(site,kind):
    client,revision,replace,ns=site; r=call(client,kind,revision);assert r.status_code==200,r.text
    assert library.get(ID)['source']==SOURCE
    assert library.get(ID)['updated_at']>revision

@pytest.mark.parametrize('kind,hook',[('edit','update_revision'),('highlight','set_highlights_revision'),('generate','add_generated_enhancement')])
def test_replacement_during_operation(site,monkeypatch,kind,hook):
    client,revision,replace,ns=site; original=getattr(library,hook)
    def swap(*args,**kw):
        replace();return original(*args,**kw)
    monkeypatch.setattr(library,hook,swap)
    r=call(client,kind,revision);assert r.status_code==409,r.text
    saved=library.get(ID);assert saved['source']==OTHER and saved['title']=='Original' and saved['updated_at']==revision and saved['highlights'] is None and saved['translations']=={}
