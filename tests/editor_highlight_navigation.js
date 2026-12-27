"use strict";
// Run: node tests/editor_highlight_navigation.js [path/to/static/index.html]
async function run(html){
 const names=["highlightSourceMatches","highlightStillAvailable","renderHighlights","renderEditorHighlights","verifySavedRecord","openEditor"];
 const extract=name=>{
   const start=html.search(new RegExp("^ (?:async )?function "+name+"\\(","m"));
   if(start<0)return "";
   const end=html.indexOf("\n }",start);if(end<0)throw Error(name);
   return html.slice(start,end+3);
 };
 const make=Function(names.map(extract).join("\n")+[
 'const nodes=new Map();',
 'function node(){return {children:[],textContent:"",hidden:false,append(...x){this.children.push(...x)},appendChild(x){this.children.push(x)},replaceChildren(...x){this.children=x},scrollIntoView(){}}}',
 'const document={createElement:()=>node()};function $(id){if(!nodes.has(id))nodes.set(id,node());return nodes.get(id)}',
 'function addButton(target,title,handler){const n=node();n.textContent=title;n.handler=handler;target.appendChild(n)}',
 'function sourceTime(x){return String(x)}',
 'function renderDownloads(){} function renderEditorWarnings(){} function renderEditorSummary(){} function rememberEditorSource(){} function editorNeedsSavedRefresh(){return false} function updateEditorGenerationControls(){}',
 'function hasAudioReviewRegion(){return true}',
 'function showStatus(title,detail){$("error").textContent=title+": "+detail}',
 'let editing=null,editorDirty=false,editorSession=0,editorRevision=0,editorLastSave=null,editorPage=0,perPage=1,editorSaving=false,editorGenerating=false,editorHighlighting=false;',
 'let current=null,shown=[];async function readStatus(){return JSON.parse(JSON.stringify(current))}',
 'function showEditorPage(){shown.push(editorPage)} function jumpEditorSource(i){editorPage=i;showEditorPage()}',
 'return {openEditor,node:$,setCurrent:r=>{current=r},mutate:fn=>fn(editing),page:()=>editorPage,shown:()=>shown,clear:()=>{shown=[]}};'
 ].join("\n"));
 const app=make(),id="a".repeat(32),clone=x=>JSON.parse(JSON.stringify(x));
 const record={id,title:"Test",language:"el",method:"whisper",updated_at:2,
 segments:[{start:0,end:1,text:"Intro"},{start:2,end:6,text:"Ελληνικά",speaker:"Speaker 1"},{start:3,end:5,text:"Final",speaker:"Speaker 2"}],
 translations:{},summary:null,highlights:{source_segment_count:3,selected_segment_count:2,excerpts:[{start:2,end:6,text:"Ελληνικά\nFinal",segment_indices:[1,2]}],warnings:[]}};
 // The source is intentionally the same mutable object used by the editor.
 const results=[];
 async function check(name,fn){try{results.push({name,pass:!!await fn()})}catch(e){results.push({name,pass:false,error:String(e)})}}
 async function nav(mutate,valid){
   app.setCurrent(clone(record));await app.openEditor(id);
   const button=app.node("editor-highlights-result").children[2].children[0];
   if(!button.handler)throw Error("missing valid source button: "+app.node("error").textContent);
   mutate&&app.mutate(mutate);app.clear();button.handler();
   return valid?app.page()===1&&app.shown().join()==="1"&&app.node("editor-message").textContent==="":
     app.page()===0&&app.shown().length===0&&app.node("editor-message").textContent.includes("requested highlight is no longer available");
 }
 await check("unchanged bilingual overlapping cues navigate",()=>nav(null,true));
 await check("unrelated title edit remains navigable",()=>nav(r=>r.title="Retitled",true));
 await check("unrelated segment text edit remains navigable",()=>nav(r=>r.segments[0].text="Revised intro",true));
 await check("unsaved first cue text edit stops navigation",()=>nav(r=>r.segments[1].text="Αλλαγή",false));
 await check("unsaved later cue text edit stops navigation",()=>nav(r=>r.segments[2].text="Edited",false));
 await check("unsaved speaker edit stops stale attribution",()=>nav(r=>r.segments[2].speaker="Speaker 3",false));
 await check("interior cue start edit with unchanged excerpt range stops navigation",()=>nav(r=>r.segments[2].start=4,false));
 await check("interior cue end edit with unchanged excerpt range stops navigation",()=>nav(r=>r.segments[2].end=5.5,false));
 await check("removed saved highlights stop navigation",()=>nav(r=>r.highlights=null,false));
 await check("replaced saved selection stops navigation",()=>nav(r=>{r.highlights.excerpts=[{start:0,end:1,text:"Intro",segment_indices:[0]}]},false));
 await check("detached button after switching record does not navigate",async()=>{
   app.setCurrent(clone(record));await app.openEditor(id);
   const button=app.node("editor-highlights-result").children[2].children[0];
   const other=clone(record);other.id="b".repeat(32);app.setCurrent(other);await app.openEditor(other.id);app.clear();button.handler();
   return app.page()===0&&app.shown().length===0;
 });
 return results;
}
if(typeof module!=="undefined"&&require.main===module){
 const fs=require("node:fs");
 run(fs.readFileSync(process.argv[2]||"static/index.html","utf8")).then(results=>{for(const r of results)console.log((r.pass?"PASS ":"FAIL ")+r.name+(r.error?": "+r.error:""));if(results.some(r=>!r.pass))process.exitCode=1;});
}
