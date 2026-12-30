"use strict";
// Run: node tests/highlight_source_navigation.js [path/to/static/index.html]
function run(html){
  const functions=["highlightSourceMatches","highlightStillAvailable","renderHighlights","renderEditorHighlights","verifySavedRecord","verifyEnhancementResponse","jobFromSavedRecord","showResults","openEditor"];
  const extract=name=>{
    const re=new RegExp("^ (?:async )?function "+name+"\\(","m");
    const start=html.search(re);if(start<0)return "";
    const end=html.indexOf("\n }",start);if(end<0)throw Error("no function end "+name);
    return html.slice(start,end+3);
  };
  const make=Function(functions.map(extract).join("\n")+`
    const nodes=new Map();
    function node(){return {children:[],textContent:"",hidden:false,append(...x){this.children.push(...x)},appendChild(x){this.children.push(x)},replaceChildren(...x){this.children=x},scrollIntoView(){}}}
    const document={createElement:()=>node()};
    function $(id){if(!nodes.has(id))nodes.set(id,node());return nodes.get(id)}
    function addButton(target,title,handler){const n=node();n.textContent=title;n.handler=handler;target.appendChild(n);}
    function sourceTime(x){return String(x)}
    function renderDownloads(){} function renderWarnings(){} function renderSummary(){} function renderEditorWarnings(){} function renderEditorSummary(){}
    function rememberEditorSource(){} function editorNeedsSavedRefresh(){return false} function updateEditorGenerationControls(){} function showEditorPage(){}
    function showStatus(title,detail){$("error").textContent=title+": "+detail}
    function hasAudioReviewRegion(){return true}
    let resultJob=null,editing=null,editorDirty=false,editorSession=0,editorRevision=0,editorLastSave=null,editorPage=0,perPage=1,editorSaving=false,editorGenerating=false,editorHighlighting=false;
    let current=null;
    async function readStatus(){return JSON.parse(JSON.stringify(current))}
    return {verifySavedRecord,verifyEnhancementResponse,renderHighlights,showResults,setCurrent:r=>{current=r},node:$,page:()=>editorPage};`);
  const app=make(),id="a".repeat(32);
  const seg=[{start:0,end:1,text:"Intro"},{start:2,end:6,text:"Ελληνικά",speaker:"Speaker 1"},{start:3,end:5,text:"Final",speaker:"Speaker 2"}];
  const ex={start:2,end:6,text:"Ελληνικά\nFinal",segment_indices:[1,2]};
  const record={id,title:"Test",language:"el",method:"whisper",updated_at:2,segments:seg,translations:{},summary:null,highlights:{source_segment_count:3,selected_segment_count:2,excerpts:[ex],warnings:[]}};
  const clone=v=>JSON.parse(JSON.stringify(v));
  const results=[];
  function check(name,fn){return Promise.resolve().then(fn).then(ok=>results.push({name,pass:!!ok}),e=>results.push({name,pass:false,error:String(e)}))}
  function accepted(r){try{app.verifySavedRecord(r,id);return true}catch{return false}}
  function altered(fn){const r=clone(record);fn(r);return r}
  const job={id,library_id:id,title:"Test",language:"el",method:"whisper",segments:3,extras:{highlights:true}};
  async function nav(current,expect,warning){
    app.setCurrent(current);
    await app.showResults({...job},false,clone(record));
    const block=app.node("highlights-result").children[2];
    await block.children[0].handler();
    return app.page()===expect&&app.node("editor-message").textContent.includes(warning);
  }
  async function main(){
    await check("valid Greek/English overlapping cue geometry",()=>accepted(record));
    await check("forged quote",()=>!accepted(altered(r=>r.highlights.excerpts[0].text="Invented")));
    await check("wrong maximum end",()=>!accepted(altered(r=>r.highlights.excerpts[0].end=5)));
    await check("wrong start",()=>!accepted(altered(r=>r.highlights.excerpts[0].start=3)));
    await check("reordered indices",()=>!accepted(altered(r=>r.highlights.excerpts[0].segment_indices=[2,1])));
    await check("wrong selected count",()=>!accepted(altered(r=>r.highlights.selected_segment_count=1)));
    await check("duplicate excerpt",()=>!accepted(altered(r=>{r.highlights.excerpts.push(clone(ex));r.highlights.selected_segment_count=3})));
    await check("valid unchanged result navigation",()=>nav(record,1,""));
    await check("unrelated metadata update still navigates",()=>nav(altered(r=>{r.updated_at=3;r.title="New title"}),1,""));
    await check("deleted highlights no false navigation",()=>nav(altered(r=>{r.updated_at=3;r.highlights=null}),0,"requested highlight is no longer available"));
    await check("edited transcript no false navigation",()=>nav(altered(r=>{r.updated_at=3;r.highlights=null;r.segments[1].text="Revised"}),0,"requested highlight is no longer available"));
    await check("new valid selection excludes old highlight",()=>nav(altered(r=>{r.updated_at=3;r.highlights.selected_segment_count=1;r.highlights.excerpts=[{start:0,end:1,text:"Intro",segment_indices:[0]}]}),0,"requested highlight is no longer available"));
    await check("changed speaker with same verbatim excerpt rejects stale navigation",()=>nav(altered(r=>{r.updated_at=3;r.segments[2].speaker="Speaker 3"}),0,"requested highlight is no longer available"));
    await check("changed interior start with same range rejects stale navigation",()=>nav(altered(r=>{r.updated_at=3;r.segments[2].start=4}),0,"requested highlight is no longer available"));
    await check("changed interior end with same range rejects stale navigation",()=>nav(altered(r=>{r.updated_at=3;r.segments[2].end=5.5}),0,"requested highlight is no longer available"));
    await check("unrelated cue edit still navigates",()=>nav(altered(r=>{r.updated_at=3;r.segments[0].text="Revised intro"}),1,""));
    await check("bad generation receipt rejected",()=>{const r=altered(x=>x.highlights.excerpts[0].text="Forged");try{app.verifyEnhancementResponse(r,id,1,"highlights",{title:record.title,language:record.language,method:record.method,segments:seg.map(s=>({...s,speaker:s.speaker||""}))});return false}catch{return true}});
    await check("invalid rendered excerpt has no navigation button",()=>{const target=app.node("invalid");app.renderHighlights(target,altered(r=>r.highlights.excerpts[0].text="Forged").highlights,seg,()=>{});return !target.children[2].children[0].handler});
    return results;
  }
  return main();
}
const fs=require("node:fs");
run(fs.readFileSync(process.argv[2]||"static/index.html","utf8")).then(results=>{for(const r of results)console.log((r.pass?"PASS ":"FAIL ")+r.name+(r.error?": "+r.error:""));if(results.some(r=>!r.pass))process.exitCode=1;});
