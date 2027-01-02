// Run with node tests/test_delete_receipt_integrity.mjs
import {readFileSync} from "node:fs";
function make(html,reply,mode="normal",fingerprint=null,revision=123.456){
 const start=html.indexOf(html.includes(" const pendingLibraryDeletes=")?" const pendingLibraryDeletes=":' $("editor-delete").addEventListener');
 const end=html.indexOf(' $("recover-submission").addEventListener',start);
 if(start<0||end<0)throw Error("Missing production delete handler");
 const helperStart=html.indexOf(" function sourceQuery("),helperEnd=html.indexOf(" function addDownload(",helperStart);
 if(helperStart<0||helperEnd<0)throw Error("Missing source query helper");
 return new Function("reply","mode","editorSourceFingerprint","revision",`
   const nodes=new Map(),handlers={},calls=[],refreshes=[],statuses=[];
   let editorSession=1,editing={id:"target",title:"Unsaved text",updated_at:revision},editorDirty=true,resultJob={library_id:"target"};
   let libraryLoads=0,confirmations=0,release;
   const pending=new Promise(resolve=>{release=resolve;});
   function $(id){if(!nodes.has(id))nodes.set(id,{hidden:false,textContent:"Original "+id,value:"Unsaved text",replaceChildren(){this.textContent="";},addEventListener(e,fn){handlers[id]=fn;}});return nodes.get(id);}
   function confirm(){confirmations++;return true;}
   function renderSummary(root){root.textContent="";}
   function loadLibrary(){libraryLoads++;}
   function refreshBatchAfterLibraryChange(id){refreshes.push(id);}
   function showStatus(title,detail){statuses.push({title,detail});}
   async function api(path,opts){calls.push([opts.method,path]);if(mode!=="normal")await pending;if(reply instanceof Error)throw reply;return reply;}
 `+html.slice(helperStart,helperEnd)+html.slice(start,end)+`
   return {async run(){
     const first=handlers["editor-delete"]();
     let second;
     if(mode==="duplicate")second=handlers["editor-delete"]();
     if(mode==="switched"){editing={id:"other",title:"Other unsaved text"};editorSession++;$("editor-message").textContent="Other editor";}
     release();await first;if(second)await second;
     return {id:editing?.id,title:editing?.title,dirty:editorDirty,result:resultJob?.library_id,hidden:$("results").hidden,
       message:$("editor-message").textContent,editorHidden:$("editor").hidden,libraryLoads,refreshes,statuses,calls,confirmations};
   }};
 `)(reply,mode,fingerprint,revision);
}
async function run(html){
 const results=[];
 const httpError=(message,status)=>Object.assign(Error(message),{httpStatus:status});
 const cases=[
   ["valid",{ok:true},"valid"],["valid cleanup warning",{ok:true,cleanup_warning:"Temporary files remain."},"warning"],
   ["null",null,"uncertain"],["empty",{},"uncertain"],["false success",{ok:false},"uncertain"],
   ["string success",{ok:"true"},"uncertain"],["number success",{ok:1},"uncertain"],["array",[],"uncertain"],
   ["wrong identity",{ok:true,id:"foreign"},"uncertain"],
   ["null warning",{ok:true,cleanup_warning:null},"uncertain"],["object warning",{ok:true,cleanup_warning:{message:"bad"}},"uncertain"],
   ["empty warning",{ok:true,cleanup_warning:" "},"uncertain"],["network error",Error("Network disconnected"),"uncertain"],
   ["server error",httpError("Server error",500),"uncertain"],["timeout",httpError("Timeout",408),"uncertain"],
   ["forbidden",httpError("Forbidden",403),"failed"]
 ];
 for(const [name,reply,kind] of cases){
   const x=await make(html,reply).run();
   const success=kind==="valid"||kind==="warning";
   const pass=x.calls.length===1&&x.calls[0][0]==="DELETE"&&x.calls[0][1]==="/api/library/target?expected_updated_at=123.456"&&
     (success?!x.id&&!x.result&&!x.dirty&&x.hidden&&x.editorHidden&&x.libraryLoads===1&&x.refreshes.join()==="target"&&
       (kind==="warning"?x.statuses.length===1&&x.statuses[0].detail===reply.cleanup_warning:x.statuses.length===0):
       x.id==="target"&&x.title==="Unsaved text"&&x.result==="target"&&x.dirty&&!x.hidden&&!x.editorHidden&&x.libraryLoads===0&&x.refreshes.length===0&&
       (kind==="uncertain"?x.message.includes("Delete not confirmed")&&x.message.includes("before retrying"):x.message.includes("Delete failed")&&!x.message.includes("before retrying")));
   results.push({name,pass,...x});
 }
 for(const [name,reply,mode,ok] of [
   ["duplicate click",{ok:true},"duplicate",true],
   ["switched editor valid",{ok:true},"switched",true],
   ["switched editor uncertain",{ok:false},"switched",false]
 ]){
   const x=await make(html,reply,mode).run();
   const pass=x.calls.length===1&&x.confirmations===1&&(mode==="duplicate"?!x.id&&!x.result&&x.libraryLoads===1&&x.refreshes.length===1:
     x.id==="other"&&x.title==="Other unsaved text"&&x.dirty&&x.message==="Other editor"&&
     (ok?!x.result&&x.libraryLoads===1&&x.refreshes.length===1:x.result==="target"&&x.libraryLoads===0&&x.refreshes.length===0&&x.statuses.some(s=>s.title==="Delete not confirmed")));
   results.push({name,pass,...x});
 }
 const fingerprint="a".repeat(64);
 for(const [name,reply,success,revision] of [
   ["bound successful deletion",{ok:true},true,123.456],
   ["bound stale-source conflict",httpError("The library rejected the deletion. Saved records were not changed.",409),false,123.456],
   ["bound stale-revision conflict",httpError("The saved transcript changed. Reload it before deleting.",409),false,123.456],
   ["bound unavailable revision",{ok:true},true,null]
 ]){
   const x=await make(html,reply,"normal",fingerprint,revision).run();
   const pass=x.calls.length===1&&x.calls[0][1]==="/api/library/target?source_fingerprint="+fingerprint+"&expected_updated_at="+(revision===null?"unavailable":revision)&&
     (success?!x.id&&!x.result&&x.libraryLoads===1:x.id==="target"&&x.title==="Unsaved text"&&x.dirty&&
       x.result==="target"&&x.libraryLoads===0&&x.message.includes("Delete failed"));
   results.push({name,pass,...x});
 }
 return results;
}
const html=readFileSync(new URL("../static/index.html",import.meta.url),"utf8");
const results=await run(html);
for(const result of results)console.log(JSON.stringify(result));
if(results.some(r=>!r.pass))process.exitCode=1;
