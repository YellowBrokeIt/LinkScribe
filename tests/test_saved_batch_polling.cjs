async function runSuite(html) {
 const begin=html.indexOf(" async function viewSavedBatch(id){"), end=html.indexOf(" async function loadSavedBatches(){",begin);
 if(begin<0||end<0)throw Error("production function missing");
 const fn=html.slice(html.indexOf(" function verifyBatchStatus("),html.indexOf(" function renderBatch("))+html.slice(begin,end);
 const create=new Function("$","api","readStatus","renderBatch","delay", "let batchViewRequest=0,batchLibraryRevision=0;\n"+fn+"\nreturn {viewSavedBatch,invalidate:()=>++batchViewRequest};");
 const check=(condition,msg)=>{if(!condition)throw Error(msg);};
 const error=(message,retry=true)=>Object.assign(new Error(message),{statusRetryable:retry});
 const data=(status,id="one")=>({status,id,stage:"Test",total:0,completed:0,failed:0,with_warnings:0,jobs:[],failed_sources:[]});
 function harness(queue){
   const els={"saved-batch-status":{textContent:""},"library-feedback":{textContent:"Restore complete"},"batch-results":{hidden:false,scrollIntoView(){}}};
   const seen=[],reads=[],delays=[],status=[];
   const read=async(url)=>{reads.push(url);const item=queue.shift();if(item instanceof Error)throw item;if(item===undefined)throw Error("unexpected read");return await item;};
   const app=create(id=>els[id],read,read,b=>{seen.push(b.id);els["batch-results"].hidden=false;},async(ms)=>{delays.push(ms);status.push(els["saved-batch-status"].textContent);});
   return {els,seen,reads,delays,status,app};
 }
 const cases={
   async transientInitial(){const t=harness([error("offline"),data("done")]);await t.app.viewSavedBatch("one");check(t.reads.length===2&&t.seen.length===1,"did not recover");check(t.status[0].includes("1/2"),"missing retry feedback");check(t.els["saved-batch-status"].textContent==="","stale feedback");},
   async resetsAfterSuccess(){const t=harness([error("offline"),error("timeout"),data("working"),error("offline"),error("timeout"),data("done")]);await t.app.viewSavedBatch("one");check(t.reads.length===6&&t.seen.length===2,"retry counter did not reset");check(t.delays.every(x=>x===1700),"changed polling interval");},
   async initialExhaustion(){const t=harness([error("offline"),error("timeout"),error("timeout")]);await t.app.viewSavedBatch("one");check(t.reads.length===3&&t.seen.length===0,"incorrect retry bound");check(t.els["batch-results"].hidden,"previous batch remains visible");check(t.els["saved-batch-status"].textContent.includes("may still be processing"),"missing unknown status warning");check(t.els["library-feedback"].textContent==="Restore complete","restore feedback overwritten");},
   async staleSnapshot(){const t=harness([data("working"),error("offline"),error("timeout"),error("timeout")]);await t.app.viewSavedBatch("one");check(t.seen.length===1&&!t.els["batch-results"].hidden,"lost valid snapshot");check(t.els["saved-batch-status"].textContent.includes("may be outdated"),"snapshot not marked stale");},
   async terminalError(){const t=harness([error("not found",false)]);await t.app.viewSavedBatch("one");check(t.reads.length===1&&t.delays.length===0,"retried permanent error");check(t.els["saved-batch-status"].textContent.includes("not found"),"missing error");},
   async superseded(){let reject;const pending=new Promise((_,r)=>{reject=r;});const t=harness([pending,data("done","two")]);const first=t.app.viewSavedBatch("one");await t.app.viewSavedBatch("two");reject(error("old failure"));await first;check(t.seen.join(",")==="two"&&t.reads.length===2,"old selection continued");check(t.els["saved-batch-status"].textContent===""&&t.els["library-feedback"].textContent==="Restore complete","old failure overwrote feedback");},
   async invalidated(){let reject;const pending=new Promise((_,r)=>{reject=r;});const t=harness([pending]);const first=t.app.viewSavedBatch("one");t.app.invalidate();reject(error("old failure"));await first;check(t.reads.length===1&&t.delays.length===0,"obsolete selection retried");check(t.els["library-feedback"].textContent==="Restore complete","old failure overwrote feedback");}
 };
 const results=[];
 for(const [name,test] of Object.entries(cases)){try{await test();results.push({name,pass:true});}catch(e){results.push({name,pass:false,error:e.message});}}
 return results;
}
const fs=require("node:fs");
const path=require("node:path");
runSuite(fs.readFileSync(path.join(__dirname,"../static/index.html"),"utf8")).then(results=>{for(const r of results)console.log(JSON.stringify(r));if(results.some(r=>!r.pass))process.exitCode=1;}).catch(e=>{console.error(e);process.exitCode=1;});
