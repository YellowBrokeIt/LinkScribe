// Controlled V8 regression of exact production receipt/submit/restore functions.
"use strict";
async function run(source){
 const extract=(a,b)=>{const i=source.indexOf(a),j=source.indexOf(b,i);if(i<0||j<0)throw Error("source anchor");return source.slice(i,j);};
 const block=extract(" let tab="," let editorSession=")+"\n"+extract(" function setWorking("," // Bound the entire status GET")+"\n"+extract(' form.addEventListener("submit"'," let libraryQuery=");
 const key="11".repeat(16),id="ab".repeat(16),other="cd".repeat(16);
 const response=(status,body)=>({ok:status>=200&&status<300,status,json:async()=>body});
 const assert=(ok,msg)=>{if(!ok)throw Error(msg);};
 function harness(initial,post,lookup,mode="link",secure=true){
   let value=initial===null?null:JSON.stringify(initial),handler,allow=false,n=16;
   const calls=[],tracks=[],statuses=[],nodes={},prompts=[];
   const $=name=>nodes[name]??={disabled:false,hidden:true,checked:false,value:"",files:[]};
   $("consent").checked=true;$("url").value="https://example.test/a";$("batch-urls").value="https://example.test/a";$("file").files=[{name:"private.wav"}];
   const form={addEventListener:(type,fn)=>{if(type==="submit")handler=fn;}};
   const storage={getItem:()=>value,setItem:(k,v)=>{value=v;},removeItem:()=>{value=null;}};
   const crypto={getRandomValues:bytes=>{if(!secure)throw Error("no crypto");return bytes.fill(++n);}};
   const fetch=async(url,options)=>{calls.push({url,method:options.method,key:options.headers?.["X-LinkScribe-Submission-Key"],receipt:value===null?null:JSON.parse(value)});return post(url,options);};
   const readStatus=async url=>{calls.push({url,method:"GET"});return lookup(url);};
   const showStatus=(title,detail)=>statuses.push({title,detail});
   const trackJob=async id=>{tracks.push(["job",id]);$("submit").disabled=false;};
   const trackBatch=async id=>{tracks.push(["batch",id]);$("submit").disabled=false;};
   const confirm=msg=>{prompts.push(msg);return allow;};
   const chooseTab=()=>{};
   const showStatusUnavailable=e=>{showStatus("Status unavailable",e.message);$("submit").disabled=false;};
   class FormData{set(){}}
   const fn=new Function("$","form","sessionStorage","crypto","fetch","readStatus","showStatus","showStatusUnavailable","trackJob","trackBatch","confirm","chooseTab","FormData",block+"\nreturn {select:v=>tab=v,restore:()=>restoreSubmission()};");
   const api=fn($,form,storage,crypto,fetch,readStatus,showStatus,showStatusUnavailable,trackJob,trackBatch,confirm,chooseTab,FormData);
   api.select(mode);
   return {submit:()=>handler({preventDefault(){}}),restore:api.restore,calls,tracks,statuses,prompts,allow:()=>{allow=true;},receipt:()=>value===null?null:JSON.parse(value),working:()=>$("submit").disabled,button:()=>!$("recover-submission").hidden};
 }
 const missing=async()=>{throw Object.assign(Error("not found"),{httpStatus:404});};
 const lost=async()=>{throw new TypeError("lost");};
 const noPost=async()=>{throw Error("unexpected POST");};
 const checks=[];
 for(const mode of ["link","upload","batch"]){
   checks.push(["normal "+mode,async()=>{
     const h=harness(null,async()=>response(200,{id}),missing,mode);await h.submit();
     assert(h.calls.length===1&&h.calls[0].key===key,"key header missing");
     assert(JSON.stringify(h.calls[0].receipt)===JSON.stringify({state:"unconfirmed",tab:mode,key}),"pre-POST receipt missing or contains private fields");
     assert(h.tracks[0]?.[0]===(mode==="batch"?"batch":"job")&&h.tracks[0]?.[1]===id,"normal tracker");
   }]);
   checks.push(["lost response "+mode,async()=>{
     const h=harness(null,lost,async url=>{assert(url==="/api/submissions/"+key,"wrong lookup URL");return {kind:mode,id};},mode);await h.submit();
     assert(h.calls.map(c=>c.method).join()==="POST,GET"&&h.tracks[0]?.[1]===id,"lost acknowledgement not recovered");
     assert(h.receipt()?.state==="accepted"&&h.receipt()?.id===id&&!h.working(),"recovery state");
   }]);
   checks.push(["reload unknown "+mode,async()=>{
     const h=harness({state:"unconfirmed",tab:mode,key},noPost,async()=>({kind:mode,id}),mode);await h.restore();
     assert(h.calls.length===1&&h.calls[0].method==="GET"&&h.tracks[0]?.[1]===id,"reload did not recover");
   }]);
 }
 checks.push(["duplicate conflict resolves existing receipt",async()=>{
   const h=harness(null,async()=>response(409,{detail:"duplicate"}),async()=>({kind:"link",id}));await h.submit();
   assert(h.calls.map(c=>c.method).join()==="POST,GET"&&h.tracks[0]?.[1]===id,"409 discarded");
 }]);
 checks.push(["404 keeps key, manual read later recovers",async()=>{
   let attempts=0;const h=harness(null,lost,async()=>{if(++attempts===1)return missing();return {kind:"link",id};});await h.submit();
   assert(h.receipt()?.key===key&&h.statuses.at(-1)?.title==="Submission not confirmed"&&!h.working()&&h.button(),"404 lost uncertainty or retry button");
   await h.restore();assert(h.calls.map(c=>c.method).join()==="POST,GET,GET"&&h.tracks[0]?.[1]===id&&!h.button(),"retry replayed POST or failed");
 }]);
 for(const [name,lookup] of [["wrong kind",async()=>({kind:"batch",id})],["bad ID",async()=>({kind:"link",id:"wrong"})],["outage",async()=>{throw Error("unavailable");}]]){
   checks.push([name+" remains uncertain",async()=>{
     const h=harness(null,lost,lookup);await h.submit();
     assert(h.receipt()?.key===key&&h.tracks.length===0&&!h.working()&&h.button(),"invalid lookup accepted");
     await h.submit();assert(h.calls.length===2&&h.prompts.length===1,"confirmation bypass");
   }]);
 }
 checks.push(["definite rejection preserves prior receipt",async()=>{
   const prior={state:"unconfirmed",tab:"link",key:other};const h=harness(prior,async()=>response(422,{detail:"invalid"}),missing);h.allow();await h.submit();
   assert(h.calls.length===1&&h.receipt()?.key===other&&h.statuses.at(-1)?.title==="Could not start","prior receipt lost");
 }]);
 checks.push(["legacy unconfirmed receipt preserved",async()=>{
   const h=harness({state:"unconfirmed"},noPost,missing);await h.restore();assert(h.calls.length===0&&h.statuses.at(-1)?.title==="Submission not confirmed","legacy unknown misread");
 }]);
 checks.push(["legacy accepted receipt restored",async()=>{
   const h=harness({state:"accepted",tab:"upload",id:"old-id"},noPost,missing);await h.restore();assert(h.calls.length===0&&h.tracks[0]?.[1]==="old-id","legacy accepted lost");
 }]);
 checks.push(["secure key failure prevents submission",async()=>{
   const h=harness(null,noPost,missing,"link",false);await h.submit();assert(h.calls.length===0&&h.receipt()===null&&h.statuses.at(-1)?.title==="Could not start","insecure fallback");
 }]);
 checks.push(["concurrent submit during lookup blocked",async()=>{
   let resolve;const h=harness(null,lost,()=>new Promise(r=>resolve=r));const pending=h.submit();
   for(let i=0;i<12&&!resolve;i++)await Promise.resolve();
   assert(resolve&&h.working()&&!h.button(),"lookup not working");await h.submit();assert(h.calls.length===2,"duplicate POST");
   resolve({kind:"link",id});await pending;assert(h.tracks.length===1,"not tracked once");
 }]);
 const results=[];for(const [name,fn] of checks){try{await fn();results.push({name,pass:true});}catch(e){results.push({name,pass:false,error:e.message});}}return results;
}
module.exports=run;
if(require.main===module){
 run(require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/index.html"),"utf8")).then(results=>{for(const r of results)console.log((r.pass?"PASS ":"FAIL ")+r.name+(r.error?": "+r.error:""));if(results.some(r=>!r.pass))process.exitCode=1;});
}
