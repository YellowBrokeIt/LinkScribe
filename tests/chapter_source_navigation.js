"use strict";
// Run: node tests/chapter_source_navigation.js [path/to/static/index.html]
async function run(html){
  const functions=["sourceTime","renderSummary","chapterStillAvailable","renderEditorSummary","renderEditorHighlights","highlightSourceMatches","highlightStillAvailable","verifySavedRecord","jobFromSavedRecord","showResults","openEditor"];
  const extract=name=>{
    const re=new RegExp("^ (?:async )?function "+name+"\\(","m");
    const start=html.search(re);if(start<0)return "";
    const end=html.indexOf("\n }",start);if(end<0)throw Error("no function end "+name);
    return html.slice(start,end+3);
  };
  const make=Function(functions.map(extract).join("\n")+
    'const nodes=new Map();'+
    'function node(){return {children:[],textContent:"",hidden:false,append(...x){this.children.push(...x)},appendChild(x){this.children.push(x)},replaceChildren(...x){this.children=x},scrollIntoView(){}}}'+
    'const document={createElement:()=>node()};function $(id){if(!nodes.has(id))nodes.set(id,node());return nodes.get(id)}'+
    'function addButton(target,title,handler){const n=node();n.textContent=title;n.handler=handler;target.appendChild(n)}'+
    'function renderDownloads(){} function renderWarnings(){} function renderHighlights(){} function renderEditorWarnings(){} function rememberEditorSource(){} function editorNeedsSavedRefresh(){return false} function updateEditorGenerationControls(){} function showEditorPage(){}'+
    'function showStatus(title,detail){$("error").textContent=title+": "+detail} function hasAudioReviewRegion(){return true}'+
    'let resultJob=null,editing=null,editorDirty=false,editorSession=0,editorRevision=0,editorLastSave=null,editorPage=0,perPage=1,editorSaving=false,editorGenerating=false,editorHighlighting=false,jumps=[];'+
    'let current=null;async function readStatus(){return JSON.parse(JSON.stringify(current))} function jumpEditorSource(i){jumps.push(i)}'+
    'return {showResults,renderEditorSummary,renderSummary,setCurrent:r=>{current=r},setEditing:r=>{editing=r},node:$,page:()=>editorPage,jumps:()=>jumps,clearJumps:()=>{jumps=[]}};');
  const app=make(),id="a".repeat(32);
  const record={id,title:"Test",language:"el",method:"whisper",updated_at:2,
    segments:[{start:0,end:1,text:"Intro"},{start:2,end:6,text:"Ελληνικά",speaker:"Speaker 1"},{start:3,end:5,text:"Final"}],
    translations:{},summary:{summary:"Draft",key_points:["Point"],chapters:[{start:2,title:"Απόφαση"}]},highlights:null};
  const clone=v=>JSON.parse(JSON.stringify(v));
  const changed=fn=>{const r=clone(record);r.updated_at=3;fn(r);return r};
  const job={id,library_id:id,title:"Test",language:"el",method:"whisper",segments:3,extras:{summary:true}};
  const results=[];
  async function check(name,fn){try{results.push({name,pass:!!await fn()})}catch(e){results.push({name,pass:false,error:String(e)})}}
  const button=id=>app.node(id).children.at(-1).children[0];
  async function nav(current,valid){
    app.setCurrent(current);app.clearJumps();
    await app.showResults({...job},false,clone(record));
    await button("summary-result").handler();
    const message=app.node("editor-message").textContent;
    return app.page()===(valid?1:0)&&(valid?app.jumps().join()==="1"&&message==="":app.jumps().length===0&&message.includes("requested chapter could not be located"));
  }
  await check("unchanged bilingual chapter opens exact row",()=>nav(record,true));
  await check("unrelated metadata update still navigates",()=>nav(changed(r=>r.title="Retitled"),true));
  await check("summary deleted with unchanged timestamp",()=>nav(changed(r=>r.summary=null),false));
  await check("summary chapter renamed at same timestamp",()=>nav(changed(r=>r.summary.chapters[0].title="Different"),false));
  await check("summary no longer includes chapter",()=>nav(changed(r=>r.summary.chapters=[]),false));
  await check("source text changed at same timestamp",()=>nav(changed(r=>r.segments[1].text="Revised"),false));
  await check("source end changed",()=>nav(changed(r=>r.segments[1].end=7),false));
  await check("source speaker changed",()=>nav(changed(r=>r.segments[1].speaker="Speaker 2"),false));
  await check("source start changed",()=>nav(changed(r=>r.segments[1].start=2.5),false));
  await check("summary prose changed but chapter and source retained",()=>nav(changed(r=>r.summary.summary="New draft"),true));
  await check("editor unchanged chapter jumps",()=>{app.setEditing(clone(record));app.clearJumps();app.renderEditorSummary(clone(record));button("editor-summary-result").handler();return app.jumps().join()==="1"});
  await check("editor unsaved cue text is not mistaken for saved chapter source",()=>{app.setEditing(changed(r=>r.segments[1].text="Unsaved"));app.clearJumps();app.renderEditorSummary(clone(record));button("editor-summary-result").handler();return app.jumps().length===0&&app.node("editor-message").textContent.includes("requested chapter is no longer available")});
  await check("legacy missing chapter timestamp remains non-clickable",()=>{const r=changed(x=>x.summary.chapters[0].start=99);app.renderSummary(app.node("missing"),r.summary,r.segments,()=>{});return !button("missing").handler&&button("missing").textContent.includes("source segment unavailable")});
  return results;
}
if(typeof module!=="undefined"&&require.main===module){
  const fs=require("node:fs");
  run(fs.readFileSync(process.argv[2]||"static/index.html","utf8")).then(results=>{for(const r of results)console.log((r.pass?"PASS ":"FAIL ")+r.name+(r.error?": "+r.error:""));if(results.some(r=>!r.pass))process.exitCode=1;});
}
