"""Isolated real Chromium editor regression; no server or model required.
Pass static/index.html (normal) or an exact extracted JS fragment (--fragment).
"""
import argparse
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("--fragment", action="store_true")
parser.add_argument("--chromium")
args = parser.parse_args()
source = args.source.read_text(encoding="utf-8")

def cut(a, b):
    start = source.index(a)
    return source[start:source.index(b, start)]

if not args.fragment:
    source = (cut(" function verifySavedRecord(", " async function showResults(")
              if " function verifySavedRecord(" in source else "") + cut(
        " function rememberEditorSource(", " function editorValidationMessage(") + cut(
        " function renderEditorTranslations(", ' $("editor-prev").addEventListener')

fixture = """<main id="editor"><input id="edit-title"><button id="editor-highlights"></button>
<button id="editor-save"></button><div id="editor-message"></div><div id="editor-downloads"></div>
<div id="editor-highlights-result"></div><div id="editor-rows"></div><div id="editor-translation-note"></div>
<div id="editor-page-label"></div><button id="editor-prev"></button><button id="editor-next"></button></main>
<div id="status"></div>"""
stubs = """
const $=id=>document.getElementById(id);
let editing=null,editorSession=0,editorRevision=0,editorPage=0,perPage=20,editorDirty=false;
let editorSaving=false,editorGenerating=false,editorHighlighting=false,editorSavedSource=null,editorLastSave=null;
let replies=[],reads=0;
async function readStatus(){reads++;if(!replies.length)throw Error('unexpected GET');return replies.shift();}
window.confirm=()=>true;
function markEditorDirty(){editorDirty=true;editorRevision++;}
function showStatus(title,detail){$('status').textContent=title+': '+detail;}
function renderDownloads(root,path,record){root.textContent=JSON.stringify(record);}
function renderEditorWarnings(){} function renderEditorSummary(){} function renderHighlights(){}
function editorNeedsSavedRefresh(){return false;} function updateEditorGenerationControls(){}
function hasAudioReviewRegion(){return true;} function jumpEditorReview(){} function jumpEditorSource(){}
"""
old = {"id":"saved", "title":"Original", "language":"en", "method":"whisper", "updated_at":1,
       "segments":[{"start":0,"end":1,"text":"Original speech","speaker":"Speaker 1"}],
       "translations":{"el":[{"start":0,"end":1,"text":"Αρχικό κείμενο","speaker":"Speaker 1"}]},
       "summary":None,"highlights":None}
good = {**old,"title":"Updated","updated_at":2,"segments":[{"start":0,"end":1,"text":"Updated speech","speaker":"Speaker 2"}],
        "translations":{"el":[{"start":0,"end":1,"text":"Νέο κείμενο","speaker":"Speaker 2"}]}}
invalid = [
    ("missing segments", {k:v for k,v in good.items() if k != "segments"}),
    ("empty segments", {**good,"segments":[]}),
    ("string timestamp", {**good,"segments":[{"start":"0","end":1,"text":"Updated speech"}]}),
    ("invalid speaker", {**good,"segments":[{"start":0,"end":1,"text":"Updated speech","speaker":12}]}),
    ("wrong translation timing", {**good,"translations":{"el":[{"start":0,"end":2,"text":"wrong"}]}}),
    ("invalid highlight", {**good,"highlights":{}}),
    ("invalid chapter", {**good,"summary":{"summary":"Draft","key_points":[],"chapters":[None]}}),
]
cases = [(name, [value], False, False) for name,value in invalid] + [
    ("two stale reads", [{**good,"updated_at":1}]*2, False, True),
    ("two intermediate stale reads", [{**good,"updated_at":1.5}]*2, False, True),
    ("fresh second read", [{**good,"updated_at":1},good], True, True),
    ("valid saved record", [good], True, False),
    ("legacy missing revision", [{**good,"updated_at":None}], True, False),
]
results=[]
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=args.chromium, args=["--no-sandbox","--disable-dev-shm-usage"])
    print("Chromium",browser.version)
    for name, responses, valid, stale in cases:
        page=browser.new_page()
        page.set_content(fixture)
        page.add_script_tag(content=stubs+source)
        page.evaluate("async record=>{replies=[record];await openEditor('saved');}",old)
        page.locator('textarea').fill('Unsaved words')
        page.get_by_label('Speaker of segment 1').fill('My edited label')
        state=page.evaluate("""async ({responses,stale})=>{
          replies=responses;reads=0;if(stale)editorLastSave={id:'saved',expected:1,receipt:{updated_at:2},pending:false};
          await openEditor('saved');return {title:editing?.title, revision:editing?.updated_at,dirty:editorDirty,
          text:document.querySelector('textarea')?.value,speaker:document.querySelector('#editor-rows input')?.value,
          translation:document.querySelector('[lang=el]')?.textContent,status:$('status').textContent,reads};
        }""",{"responses":responses,"stale":stale})
        if valid:
            passed=(state.get("title")=="Updated" and state.get("text")=="Updated speech" and
                    state.get("speaker")=="Speaker 2" and state.get("translation")=="Νέο κείμενο" and
                    not state["dirty"] and not state["status"] and state["reads"]==(2 if stale else 1))
        else:
            passed=(state.get("title")=="Original" and state.get("revision")==1 and state["dirty"] and
                    state.get("text")=="Unsaved words" and state.get("speaker")=="My edited label" and
                    state.get("translation")=="Αρχικό κείμενο" and state["status"].startswith("Cannot open transcript:") and
                    state["reads"]==(2 if stale else 1))
        results.append({"case":name,"passed":passed,**state})
        page.close()
    browser.close()
for row in results:
    print(json.dumps(row,ensure_ascii=False))
print(f"{sum(row['passed'] for row in results)}/{len(results)} passed")
raise SystemExit(0 if all(row['passed'] for row in results) else 1)
