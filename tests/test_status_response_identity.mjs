// Run with node tests/test_status_response_identity.mjs
import {readFileSync} from "node:fs";
function make(html, responses){
  const cut=(a,b)=>{const start=html.indexOf(a),end=html.indexOf(b,start);if(start<0||end<0)throw Error("Missing production function");return html.slice(start,end);};
  return new Function("responses",cut(" let batchViewRequest=0,"," let editorSession=")+`
    let tab="batch",currentBatch="expected",currentJob="expected";
    const nodes=new Map(),renders=[],receipts=[],errors=[],paths=[],delays=[];
    function $(id){if(!nodes.has(id))nodes.set(id,{hidden:false,textContent:"",scrollIntoView(){}});return nodes.get(id);}
    async function readStatus(path){paths.push(path);if(!responses.length)throw Error("Unexpected extra status read");return responses.shift();}
    function renderBatch(batch){renders.push(batch.id);displayedBatch=batch;displayedBatchView=batchViewRequest;$("batch-refresh-status").textContent="";}
    async function showResults(job){renders.push(job.id);}
    function clearSubmissionReceipt(id,kind){receipts.push([id,kind]);}
    function showStatusUnavailable(e){errors.push(e.message);}
    function retryStatus(){return false;}
    function setWorking(){} function showStatus(){} function loadSavedBatches(){}
    async function delay(ms){delays.push(ms);}
    `+cut(" async function trackJob("," function renderBatch(")+cut(" async function trackBatch("," $(\"copy\").addEventListener")+cut(" async function viewSavedBatch("," async function loadSavedBatches()")+`
    return {renders,receipts,errors,paths,delays,nodes,
      job:()=>trackJob("expected"),batch:()=>trackBatch("expected",batchViewRequest),
      selected:()=>viewSavedBatch("expected"),
      refresh:()=>{displayedBatch={id:"expected",status:"done",jobs:[{id:"record"}]};displayedBatchView=batchViewRequest;return refreshBatchAfterLibraryChange("record");}};
    `)(responses);
}
async function run(html){
  const results=[];
  for(const kind of ["job","batch","selected","refresh"]){
    const good={id:"expected",status:"done",jobs:[],total:1,failed:0,stage:"done"};
    const variants=[["wrong-id",{...good,id:"other"}],["missing-id",{...good,id:undefined}],["unknown-status",{...good,status:"surprise"}],["null",null],["valid-done",good],["valid-error",{...good,status:"error"}]];
    if(kind!=="job")variants.push(["missing-jobs",{...good,jobs:undefined}]);
    if(kind==="refresh")variants.push(["nonterminal-refresh",{...good,status:"working"}]);
    else variants.push(["valid-working",{...good,status:"working"}],["valid-queued",{...good,status:"queued"}]);
    for(const [name,reply] of variants){
      const valid=name.startsWith("valid-"), pending=["valid-working","valid-queued"].includes(name);
      const h=make(html,pending?[reply,good]:[reply]);let thrown=false;
      try{await h[kind]();}catch(e){thrown=true;}
      const feedback=h.nodes.get(kind==="refresh"?"batch-refresh-status":"saved-batch-status")?.textContent||"";
      const error=kind==="job"||kind==="batch"?h.errors[0]||"":feedback;
      const active=kind==="job"||kind==="batch";
      const expectedRenders=kind==="job"&&name==="valid-error"?0:pending&&kind!=="job"?2:1;
      const pass=valid?!thrown&&!error&&h.paths.length===(pending?2:1)&&h.renders.length===expectedRenders&&h.renders.every(id=>id==="expected")&&h.receipts.length===(active?1:0):
        !thrown&&h.paths.length===1&&h.renders.length===0&&h.receipts.length===0&&/identity( or (terminal )?status)? could not be confirmed/.test(error);
      results.push({kind,name,pass,paths:h.paths.length,renders:h.renders,receipts:h.receipts.length,error,thrown});
    }
  }
  return results;
}
const html=readFileSync(new URL("../static/index.html",import.meta.url),"utf8");
const results=await run(html);
for(const result of results)console.log(JSON.stringify(result));
if(results.some(r=>!r.pass))process.exitCode=1;
