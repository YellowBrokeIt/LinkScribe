/* Execute real result and editor handlers with an acknowledged saved revision.
 * A subsequent optional detail GET is unavailable; the mutation already
 * returned the committed record (or, for PUT, its required revision GET).
 */
"use strict";
async function run(html){
 const section=(a,b)=>{const start=html.indexOf(a),end=html.indexOf(b,start);if(start<0||end<=start)throw Error("missing production section "+a);return html.slice(start,end);};
 const source=section(" function addDownload("," function addButton(")+section(" async function showResults("," // A single-job acknowledgement")+section(' $("editor-highlights").addEventListener',' $("editor-delete").addEventListener');
 const id="a".repeat(32),other="b".repeat(32);
 function harness(action,opts={}){
  const nodes={},reads=[],writes=[],statuses=[];
  const node=()=>({hidden:false,disabled:false,textContent:"",children:[],appendChild(v){this.children.push(v);},replaceChildren(){this.children=[];},scrollIntoView(){},addEventListener(type,fn){this.handler=fn;}});
  const $=key=>nodes[key]??=node();
  const old={id,title:"Saved",language:"el",method:"whisper_audio",updated_at:1,segments:[{start:0,end:1,text:"Καλημέρα"}],summary:{summary:"Old summary"},highlights:{text:"Old highlight"},translations:{en:[{}],el:[{}]}};
  const saved={...old,title:"Saved new revision",updated_at:2,summary:{summary:"Committed summary"},highlights:{text:"Committed highlight"}};
  if(opts.sourceChanged){saved.segments=[{start:0,end:1,text:"Edited"}];saved.summary=null;saved.highlights=null;saved.translations={};}
  const job={id:opts.other?other:id,library_id:opts.other?other:id,status:"done",title:old.title,language:old.language,method:old.method,segments:1,preview:"Original",extras:{summary:true,highlights:true,translation_languages:["en","el"]}};
  $("results").hidden=!!opts.hidden;
  const globals={old,saved,job,$,document:{createElement:node},encodeURIComponent,
   api:async(url,options)=>{writes.push([url,options.method]);return options.method==="PUT"?{updated_at:2,source_changed:!!opts.sourceChanged}:saved;},
   readStatus:async url=>{reads.push(url);if(action==="save"&&reads.length===1)return saved;throw Error("Optional detail endpoint unavailable");},
   renderWarnings:()=>{},addButton:(n,text)=>n.appendChild({textContent:text}),renderSummary:(n,data)=>{n.data=data;},renderHighlights:(n,data)=>{n.data=data;},openEditor:()=>{},
   updateEditorGenerationControls:()=>{},rememberEditorSource:()=>{},showEditorPage:()=>{},renderEditorWarnings:()=>{},renderEditorSummary:()=>{},renderEditorTranslations:()=>{},editorValidationMessage:()=>null,loadLibrary:()=>{},showStatus:(...args)=>statuses.push(args)
  };
  const exec=new Function(...Object.keys(globals),"let editing=old,editorDirty="+(action==="save")+",editorSaving=false,editorGenerating=false,editorHighlighting=false,editorSession=1,editorRevision=1,editorLastSave=null,editorPage=0,perPage=10,tab='upload',resultJob=job;function editorNeedsSavedRefresh(){return !!editorLastSave?.pending;}"+source+"\nreturn {state:()=>({editing,resultJob,editorSaving,editorGenerating,editorHighlighting})};")(...Object.values(globals));
  const handler=action==="save"?"editor-save":action==="highlights"?"editor-highlights":"editor-generate-"+action;
  return {$,reads,writes,run:()=>$(handler).handler(),state:exec.state};
 }
 const assert=(ok,msg)=>{if(!ok)throw Error(msg);};
 function committed(h,action){
  assert(h.state().editing.updated_at===2,"editor did not adopt committed revision");
  assert(h.writes.length===1,"unexpected mutation count");
  assert(h.$("summary-result").data?.summary==="Committed summary","committed summary missing from visible result");
  assert(h.$("highlights-result").data?.text==="Committed highlight","committed highlights missing from visible result");
  assert(h.$("downloads").children.length===17,"bilingual or enhancement links missing");
  assert(h.$("downloads").children.every(a=>a.href.startsWith("/api/library/"+id+"/download/")),"non-durable links");
  assert(h.$("result-actions").children.length===1,"spurious saved-detail error");
  assert(h.reads.length===(action==="save"?1:0),"duplicate GET after committed record");
  const state=h.state();assert(!state.editorSaving&&!state.editorGenerating&&!state.editorHighlighting,"controls remain busy");
 }
 const checks=[];
 for(const action of ["save","highlights","summary","en","el"]){
  checks.push([action+" uses the committed record without another GET",async()=>{const h=harness(action);await h.run();committed(h,action);}]);
 }
 checks.push(["source-changing save clears invalidated result outputs",async()=>{
  const h=harness("save",{sourceChanged:true});await h.run();
  assert(h.reads.length===1&&h.writes.length===1,"unexpected requests");
  assert(h.$("summary-result").data===null&&h.$("highlights-result").data===null,"stale derived result");
  assert(h.$("downloads").children.length===5&&h.$("preview").textContent==="Edited","stale transcript or exports");
 }]);
 checks.push(["hidden result stays hidden when highlights complete",async()=>{
  const h=harness("highlights",{hidden:true});await h.run();
  assert(h.state().editing.updated_at===2&&h.$("results").hidden&&h.reads.length===0,"hidden result reopened or reread");
 }]);
 checks.push(["another visible transcript is not refreshed",async()=>{
  const h=harness("summary",{other:true});await h.run();
  assert(h.state().editing.updated_at===2&&h.state().resultJob.id===other&&h.reads.length===0,"unrelated result modified");
 }]);
 const results=[];
 for(const [name,fn] of checks){try{await fn();results.push({name,pass:true});}catch(e){results.push({name,pass:false,error:e.message});}}
 return results;
}
module.exports=run;
if(require.main===module){
 const html=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/index.html"),"utf8");
 run(html).then(results=>{for(const r of results)console.log((r.pass?"PASS ":"FAIL ")+r.name+(r.error?": "+r.error:""));if(results.some(r=>!r.pass))process.exitCode=1;});
}
